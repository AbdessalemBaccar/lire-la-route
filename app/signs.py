"""Temporal logic on top of the detector: tracking, confirmation and alerts.

Standard library only, so it can be tested without a GPU or any package.
Boxes are (x1, y1, x2, y2) in pixels.
"""
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass
class Detection:
    box: tuple
    label: str
    conf: float


@dataclass
class Track:
    id: int
    box: tuple
    hits: int = 0
    missed: int = 0
    votes: dict = field(default_factory=lambda: defaultdict(float))
    announced: str = ""
    first_seen: float = None   # seconds, when the tracker is given the time
    last_seen: float = None

    def add(self, det, now=None):
        self.box = det.box
        self.hits += 1
        self.missed = 0
        self.votes[det.label] += det.conf
        if now is not None:
            if self.first_seen is None:
                self.first_seen = now
            self.last_seen = now

    @property
    def duration(self):
        """Seconds between the first and the last detection of this sign."""
        if self.first_seen is None:
            return 0.0
        return self.last_seen - self.first_seen

    @property
    def label(self):
        return max(self.votes, key=self.votes.get)

    @property
    def share(self):
        """Fraction of the confidence-weighted votes won by the leading class."""
        return self.votes[self.label] / sum(self.votes.values())


def centre_distance(a, b):
    """Distance between the centres of two boxes, in units of the larger box side."""
    ax, ay = (a[0] + a[2]) / 2, (a[1] + a[3]) / 2
    bx, by = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    size = max(a[2] - a[0], a[3] - a[1], b[2] - b[0], b[3] - b[1], 1e-6)
    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5 / size


def iou(a, b):
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    area_a = (a[2] - a[0]) * (a[3] - a[1])
    area_b = (b[2] - b[0]) * (b[3] - b[1])
    return inter / (area_a + area_b - inter)


class Tracker:
    """Follows each sign across frames and lets the frames vote on its class.

    A sign is confirmed only after `min_hits` detections with a clear majority,
    which removes one-frame false alarms and class flickering.

    Time-based mode (min_time / max_gap given, and update() called with `now`):
    a frame count means different things on a 50 FPS PC and a 6 FPS Raspberry Pi
    (5 frames = 0.1 s or 0.8 s). In this mode a sign must also have been followed for
    `min_time` seconds, and a track is dropped after `max_gap` seconds without a
    detection, so the behaviour is the same whatever the frame rate.
    """

    def __init__(self, min_hits=5, min_share=0.6, max_missed=10, min_iou=0.3,
                 min_time=None, max_gap=None, max_dist=1.5):
        self.min_hits = min_hits
        self.min_share = min_share
        self.max_missed = max_missed
        self.min_iou = min_iou
        # Second way to match: boxes whose centres are closer than max_dist box sides.
        # On a slow board (a Raspberry Pi skips about 4 of 5 video frames) a sign near the
        # car moves and grows so much between two detections that its boxes hardly overlap.
        self.max_dist = max_dist
        self.min_time = min_time
        self.max_gap = max_gap
        self.tracks = []
        self._next_id = 1

    def confirmed(self, track):
        if track.hits < self.min_hits or track.share < self.min_share:
            return False
        return self.min_time is None or track.duration >= self.min_time

    def _alive(self, track, now):
        if self.max_gap is not None and now is not None and track.last_seen is not None:
            return now - track.last_seen <= self.max_gap
        return track.missed <= self.max_missed

    def update(self, detections, now=None):
        """Process one frame (taken at time `now`, in seconds, if given).
        Returns the tracks seen in this frame."""
        # Matching ignores the class on purpose: a flickering class must stay
        # on the same track so that the vote can settle it.
        # Overlapping pairs first (best overlap first), then close pairs (closest first).
        pairs = []
        for ti, t in enumerate(self.tracks):
            for di, d in enumerate(detections):
                overlap = iou(t.box, d.box)
                if overlap >= self.min_iou:
                    pairs.append(((1, overlap), ti, di))
                elif self.max_dist:
                    dist = centre_distance(t.box, d.box)
                    if dist < self.max_dist:
                        pairs.append(((0, -dist), ti, di))
        pairs.sort(reverse=True)
        used_tracks, used_dets, seen = set(), set(), []
        for _, ti, di in pairs:
            if ti in used_tracks or di in used_dets:
                continue
            used_tracks.add(ti)
            used_dets.add(di)
            self.tracks[ti].add(detections[di], now)
            seen.append(self.tracks[ti])

        for ti, track in enumerate(self.tracks):
            if ti not in used_tracks:
                track.missed += 1
        self.tracks = [t for t in self.tracks if self._alive(t, now)]

        for di, det in enumerate(detections):
            if di not in used_dets:
                track = Track(self._next_id, det.box)
                self._next_id += 1
                track.add(det, now)
                self.tracks.append(track)
                seen.append(track)
        return seen


MANDATORY = {
    "mand_bike_lane": "Bike lane",
    "mand_go_left": "Turn left",
    "mand_go_left_right": "Turn left or right",
    "mand_go_right": "Turn right",
    "mand_go_straight": "Go straight",
    "mand_go_straight_left": "Go straight or turn left",
    "mand_go_straight_right": "Go straight or turn right",
    "mand_pass_left": "Keep left",
    "mand_pass_left_right": "Pass on either side",
    "mand_pass_right": "Keep right",
    "mand_roundabout": "Roundabout, follow the direction",
}

SPECIAL = {
    "prio_give_way": "Give way",
    "prio_stop": "Stop sign ahead",
    "prio_priority_road": "Priority road",
    "forb_no_entry": "No entry",
    "forb_no_parking": "No parking",
    "forb_no_stopping": "No stopping",
    "forb_overtake_car": "No overtaking",
    "forb_overtake_trucks": "No overtaking for trucks",
    "forb_trucks": "No trucks",
    "forb_turn_left": "No left turn",
    "forb_turn_right": "No right turn",
    "forb_u_turn": "No U turn",
}

SPEED_PREFIX = "forb_speed_over_"
WEIGHT_PREFIX = "forb_weight_over_"


def speed_limit(label):
    """The limit in km/h for a speed sign, otherwise None."""
    if label.startswith(SPEED_PREFIX):
        return int(label[len(SPEED_PREFIX):])
    return None


# Modern Standard Arabic, with the words used on Tunisian roads where they differ
# (e.g. "طريق سيارة" for motorway). Speed and weight signs are built below.
ARABIC = {
    "prio_give_way": "أفسح الطريق",
    "prio_stop": "علامة قف أمامك",
    "prio_priority_road": "طريق ذات أولوية",
    "forb_no_entry": "ممنوع الدخول",
    "forb_no_parking": "ممنوع الوقوف",
    "forb_no_stopping": "ممنوع التوقف",
    "forb_overtake_car": "ممنوع التجاوز",
    "forb_overtake_trucks": "ممنوع التجاوز على الشاحنات",
    "forb_trucks": "ممنوع مرور الشاحنات",
    "forb_turn_left": "ممنوع الانعطاف إلى اليسار",
    "forb_turn_right": "ممنوع الانعطاف إلى اليمين",
    "forb_u_turn": "ممنوع الاستدارة",
    "info_bus_station": "محطة حافلات",
    "info_crosswalk": "ممر للمترجلين",
    "info_highway": "طريق سيارة",
    "info_one_way": "طريق ذات اتجاه واحد",
    "info_parking": "موقف سيارات",
    "info_taxi_parking": "موقف سيارات الأجرة",
    "warn_children": "انتباه، أطفال",
    "warn_construction": "انتباه، أشغال",
    "warn_crosswalk": "انتباه، ممر للمترجلين",
    "warn_cyclists": "انتباه، دراجات",
    "warn_left_curve": "انتباه، منعرج إلى اليسار",
    "warn_right_curve": "انتباه، منعرج إلى اليمين",
    "warn_domestic_animals": "انتباه، مرور حيوانات",
    "warn_other_dangers": "انتباه، خطر",
    "warn_poor_road_surface": "انتباه، طريق في حالة سيئة",
    "warn_roundabout": "انتباه، مفترق دائري",
    "warn_sharp_left_curve": "انتباه، منعرج خطير إلى اليسار",
    "warn_sharp_right_curve": "انتباه، منعرج خطير إلى اليمين",
    "warn_slippery_road": "انتباه، طريق زلقة",
    "warn_hump": "انتباه، مخفض سرعة",
    "warn_traffic_light": "انتباه، أضواء مرور",
    "warn_tram": "انتباه، مترو",
    "warn_two_way_traffic": "انتباه، طريق ذات اتجاهين",
    "warn_wild_animals": "انتباه، حيوانات برية",
    "mand_bike_lane": "مسلك للدراجات",
    "mand_go_left": "اتجاه إجباري إلى اليسار",
    "mand_go_left_right": "اتجاه إجباري إلى اليسار أو اليمين",
    "mand_go_right": "اتجاه إجباري إلى اليمين",
    "mand_go_straight": "اتجاه إجباري إلى الأمام",
    "mand_go_straight_left": "إلى الأمام أو إلى اليسار",
    "mand_go_straight_right": "إلى الأمام أو إلى اليمين",
    "mand_pass_left": "المرور إجباري على اليسار",
    "mand_pass_left_right": "المرور من الجهتين",
    "mand_pass_right": "المرور إجباري على اليمين",
    "mand_roundabout": "مفترق دائري، اتبع الاتجاه",
}


def phrase(label, lang="en"):
    """Sentence spoken to the driver for a class name of the dataset."""
    if lang == "ar":
        return arabic_phrase(label)
    if speed_limit(label) is not None:
        return f"Speed limit {speed_limit(label)}"
    if label.startswith(WEIGHT_PREFIX):
        tons = label[len(WEIGHT_PREFIX):].rstrip("t")
        return f"No vehicles over {tons} tons"
    if label in SPECIAL:
        return SPECIAL[label]
    if label in MANDATORY:
        return MANDATORY[label]
    kind, _, rest = label.partition("_")
    rest = rest.replace("_", " ")
    if kind == "warn":
        return f"Warning, {rest}"
    return rest.capitalize()


def arabic_phrase(label):
    if speed_limit(label) is not None:
        return f"السرعة القصوى {speed_limit(label)}"
    if label.startswith(WEIGHT_PREFIX):
        tons = label[len(WEIGHT_PREFIX):].rstrip("t").replace(".", ",")
        return f"ممنوع مرور العربات التي يتجاوز وزنها {tons} طن"
    return ARABIC.get(label, phrase(label))   # unknown class: English rather than silence


def priority(label):
    """Lower number is spoken first."""
    if label in ("prio_stop", "prio_give_way", "forb_no_entry"):
        return 0
    if label.startswith(("warn_", SPEED_PREFIX)):
        return 1
    if label.startswith("info_"):
        return 3
    return 2


@dataclass
class Alert:
    time: float
    track_id: int
    label: str
    text: str


class AlertManager:
    """Announces each confirmed sign once and remembers the speed limit."""

    def __init__(self, cooldown=8.0):
        self.cooldown = cooldown
        self.current_limit = None
        self._last_said = {}

    def update(self, tracker, seen, now):
        alerts = []
        for track in seen:
            if not tracker.confirmed(track) or track.announced == track.label:
                continue
            label = track.label
            track.announced = label
            if speed_limit(label) is not None:
                self.current_limit = speed_limit(label)
            # The cooldown covers a sign whose track was lost and recreated.
            if now - self._last_said.get(label, float("-inf")) < self.cooldown:
                continue
            self._last_said[label] = now
            alerts.append(Alert(now, track.id, label, phrase(label)))
        return sorted(alerts, key=lambda a: priority(a.label))
