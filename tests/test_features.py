"""Tests of the time-based confirmation, the trip summary, the camera thread and the Arabic text.
Run: python -m unittest discover tests"""
import os
import sys
import threading
import time
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "app"))

from signs import Alert, AlertManager, Detection, Tracker  # noqa: E402
from trip import summarise  # noqa: E402

BOX = (100, 100, 150, 150)


def drive(fps, seconds, label="forb_speed_over_50"):
    """A sign detected in every frame for `seconds`, at `fps` frames per second."""
    tracker = Tracker(min_hits=3, min_time=0.3, max_gap=0.5)
    manager, alerts = AlertManager(), []
    for i in range(int(fps * seconds)):
        now = i / fps
        alerts += manager.update(tracker, tracker.update([Detection(BOX, label, 0.8)], now), now)
    return alerts


class TimeConfirmationTests(unittest.TestCase):
    def test_same_delay_on_fast_and_slow_hardware(self):
        fast, slow = drive(50, 2), drive(6, 2)
        self.assertEqual(len(fast), 1)
        self.assertEqual(len(slow), 1)
        # both announce about 0.3 s after the sign appears (one frame of the slow one later)
        self.assertAlmostEqual(fast[0].time, 0.3, delta=0.03)
        self.assertAlmostEqual(slow[0].time, 0.33, delta=0.05)

    def test_too_short_sighting_is_ignored(self):
        self.assertEqual(drive(50, 0.2), [])   # 10 detections, but only 0.2 s

    def test_track_forgotten_after_gap(self):
        tracker = Tracker(min_hits=3, min_time=0.3, max_gap=0.5)
        tracker.update([Detection(BOX, "prio_stop", 0.9)], 0.0)
        tracker.update([], 0.4)
        self.assertEqual(len(tracker.tracks), 1)
        tracker.update([], 0.6)
        self.assertEqual(tracker.tracks, [])

    def test_fast_moving_sign_keeps_its_track(self):
        # slow board: between two detections the sign moved half its size and grew
        tracker = Tracker(min_hits=2)
        tracker.update([Detection((100, 100, 120, 120), "prio_stop", 0.9)])
        seen = tracker.update([Detection((112, 108, 138, 134), "prio_stop", 0.9)])
        self.assertEqual(len(tracker.tracks), 1)
        self.assertTrue(tracker.confirmed(seen[0]))
        # a sign far away is still a different sign
        tracker.update([Detection((400, 100, 420, 120), "prio_stop", 0.9)])
        self.assertEqual(len(tracker.tracks), 2)

    def test_frame_mode_unchanged_without_time(self):
        tracker = Tracker(min_hits=5)
        for _ in range(5):
            seen = tracker.update([Detection(BOX, "prio_stop", 0.9)])
        self.assertTrue(tracker.confirmed(seen[0]))


class TripSummaryTests(unittest.TestCase):
    ALERTS = [Alert(12, 1, "forb_speed_over_50", ""), Alert(40, 2, "prio_give_way", ""),
              Alert(75, 3, "forb_speed_over_70", ""), Alert(90, 4, "forb_speed_over_70", "")]

    def test_english(self):
        text = "\n".join(summarise(self.ALERTS, 125, 16.3))
        self.assertIn("Duration: 02:05", text)
        self.assertIn("Processing rate: 16.3 FPS", text)
        self.assertIn("Alerts: 4", text)
        self.assertIn("50 > 70", text)
        self.assertIn("2 × Speed limit 70", text)
        self.assertIn("00:40  Give way", text)

    def test_arabic(self):
        text = "\n".join(summarise(self.ALERTS, 125, 16.3, "ar"))
        self.assertIn("ملخص الرحلة", text)
        self.assertIn("أفسح الطريق", text)

    def test_no_alerts(self):
        self.assertIn("Alerts: 0", summarise([], 10, 100))


class FakeCamera:
    """Gives numbered frames at 100 FPS."""
    def __init__(self, count):
        self.i, self.count = 0, count

    def read(self):
        time.sleep(0.01)
        self.i += 1
        return (self.i <= self.count), self.i


class CameraThreadTests(unittest.TestCase):
    def test_returns_newest_frame_and_stops(self):
        from camera import LatestFrame
        cam = LatestFrame(FakeCamera(30))
        ok, first = cam.read()
        time.sleep(0.1)                 # slow processing: about 10 frames arrive meanwhile
        ok, second = cam.read()
        self.assertTrue(ok)
        self.assertGreater(second - first, 5)   # old frames were skipped
        while ok:
            ok, _ = cam.read()          # camera ends: read() reports it
        cam.stop()
        self.assertFalse(threading.Thread.is_alive(cam._thread))


class ArabicTextTests(unittest.TestCase):
    def test_draws_arabic_on_frame(self):
        from ar_text import put_text, shape
        self.assertNotEqual(shape("قف"), "قف")      # letters joined and reordered
        frame = np.zeros((100, 400, 3), np.uint8)
        put_text(frame, "السرعة القصوى 50", 390, 10, 30, (255, 255, 255), "right")
        self.assertGreater(frame.sum(), 0)
        put_text(frame, "خارج", 1000, 1000)        # outside the frame: no error


if __name__ == "__main__":
    unittest.main()
