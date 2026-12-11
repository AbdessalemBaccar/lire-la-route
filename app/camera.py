"""Read a live camera in its own thread and always hand out the NEWEST frame.

Without it, the main loop reads frames one by one from the camera's buffer. When the
detector is slower than the camera (a Raspberry Pi: about 6 detections per second for a
30 FPS camera), the buffer fills up and the program shows and announces what happened
several seconds ago. Here a thread empties the buffer all the time and keeps only the last
frame, so each detection runs on what the camera sees NOW. Frames in between are dropped,
exactly like the --realtime mode does for video files.
"""
import threading
import time


class LatestFrame:
    def __init__(self, cap):
        self.cap = cap
        self._frame = None
        self._count = 0          # number of frames read so far
        self._given = 0          # value of _count at the last read()
        self._ok = True
        self._cond = threading.Condition()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        while self._ok:
            ok, frame = self.cap.read()
            with self._cond:
                if not ok:
                    self._ok = False
                else:
                    self._frame, self._count = frame, self._count + 1
                self._cond.notify_all()

    def read(self, timeout=2.0):
        """Wait for a frame newer than the last one returned. Returns (ok, frame)."""
        end = time.monotonic() + timeout
        with self._cond:
            while self._count == self._given and self._ok:
                left = end - time.monotonic()
                if left <= 0:
                    return False, None
                self._cond.wait(left)
            if self._count == self._given:      # camera stopped
                return False, None
            self.dropped = self._count - self._given - 1
            self._given = self._count
            return True, self._frame

    def stop(self):
        self._ok = False
        self._thread.join(timeout=1.0)
