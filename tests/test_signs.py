"""Tests of the tracking and alert logic. Run: python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from signs import AlertManager, Detection, Tracker, phrase  # noqa: E402

BOX = (100, 100, 150, 150)


def run(frames, tracker=None, manager=None, fps=10.0):
    tracker, manager = tracker or Tracker(), manager or AlertManager()
    alerts = []
    for i, detections in enumerate(frames):
        alerts += manager.update(tracker, tracker.update(detections), i / fps)
    return alerts, tracker, manager


def sign(label, conf=0.8, box=BOX):
    return [Detection(box, label, conf)]


class TrackingTests(unittest.TestCase):
    def test_single_frame_false_alarm_is_ignored(self):
        alerts, _, _ = run([sign("prio_stop")] + [[]] * 20)
        self.assertEqual(alerts, [])

    def test_stable_sign_is_announced_once(self):
        alerts, _, _ = run([sign("prio_stop")] * 50)
        self.assertEqual([a.label for a in alerts], ["prio_stop"])

    def test_majority_vote_removes_flicker(self):
        frames = [sign("forb_speed_over_50")] * 8
        frames[2] = sign("forb_speed_over_80", 0.5)
        alerts, _, manager = run(frames)
        self.assertEqual([a.label for a in alerts], ["forb_speed_over_50"])
        self.assertEqual(manager.current_limit, 50)

    def test_moving_box_stays_on_one_track(self):
        frames = [sign("warn_hump", box=(100 + 5 * i, 100, 150 + 5 * i, 150)) for i in range(20)]
        alerts, tracker, _ = run(frames)
        self.assertEqual((len(alerts), len(tracker.tracks)), (1, 1))

    def test_two_signs_are_ordered_by_priority(self):
        frame = sign("info_parking") + sign("prio_stop", box=(400, 100, 450, 150))
        alerts, _, _ = run([frame] * 6)
        self.assertEqual([a.label for a in alerts], ["prio_stop", "info_parking"])

    def test_cooldown_then_repeat(self):
        seen, gap = [sign("prio_stop")] * 6, [[]] * 15
        alerts, tracker, manager = run(seen + gap + seen)
        self.assertEqual(len(alerts), 1)
        later = manager.update(tracker, tracker.update(sign("prio_stop", box=(400, 0, 450, 50))), 99.0)
        for _ in range(5):
            later += manager.update(tracker, tracker.update(sign("prio_stop", box=(400, 0, 450, 50))), 99.0)
        self.assertEqual(len(later), 1)


class PhraseTests(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(phrase("forb_speed_over_90"), "Speed limit 90")
        self.assertEqual(phrase("forb_weight_over_3.5t"), "No vehicles over 3.5 tons")
        self.assertEqual(phrase("warn_slippery_road"), "Warning, slippery road")
        self.assertEqual(phrase("info_one_way"), "One way")

    def test_every_class_has_an_arabic_sentence(self):
        yaml_file = os.path.join(os.path.dirname(__file__), "..", "data", "streetsignset", "data.yaml")
        if not os.path.exists(yaml_file):
            self.skipTest("dataset not present")
        import ast
        with open(yaml_file, encoding="utf-8") as f:
            line = next(l for l in f if l.startswith("names:"))
        for label in ast.literal_eval(line.split(":", 1)[1].strip()):
            text = phrase(label, "ar")
            self.assertTrue(any("؀" <= ch <= "ۿ" for ch in text), label)

    def test_arabic_speed_limit(self):
        self.assertEqual(phrase("forb_speed_over_50", "ar"), "السرعة القصوى 50")


if __name__ == "__main__":
    unittest.main()
