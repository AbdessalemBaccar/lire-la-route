"""Filters applied to the detector's boxes before tracking (real dashcam footage).

* min_box: boxes smaller than this (in pixels of the original frame) are too small to read
  reliably; on a 1080p dashcam a distant sign can be 10 to 20 pixels wide.
* roi: area of interest (x1, y1, x2, y2 as fractions of the frame). A box whose centre is
  outside is ignored: e.g. the bonnet and a watermark at the bottom of the picture.
The confidence threshold itself is applied by the detector (--conf).
"""
FULL = (0.0, 0.0, 1.0, 1.0)


def keep(box, width, height, min_box=0, roi=FULL):
    x1, y1, x2, y2 = box
    if min(x2 - x1, y2 - y1) < min_box:
        return False
    cx, cy = (x1 + x2) / 2 / width, (y1 + y2) / 2 / height
    return roi[0] <= cx <= roi[2] and roi[1] <= cy <= roi[3]
