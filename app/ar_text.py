"""Draw Arabic (or any Unicode) text on an OpenCV frame.

cv2.putText only knows basic Latin letters. Arabic needs three things:
  1. a font that has Arabic letters (Tahoma on Windows, DejaVu Sans on Raspberry Pi OS);
  2. "reshaping": each letter takes a different form at the start, middle or end of a word
     (arabic_reshaper);
  3. right-to-left order (python-bidi).
The text is drawn with Pillow on a small transparent picture, which is then blended onto
the frame. Pictures are cached, so a sentence is only drawn once.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import arabic_reshaper
from bidi.algorithm import get_display

FONTS = [r"C:\Windows\Fonts\tahomabd.ttf", r"C:\Windows\Fonts\tahoma.ttf",
         r"C:\Windows\Fonts\arial.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]


@lru_cache(maxsize=8)
def _font(size):
    for path in FONTS:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def shape(text):
    """Arabic letters joined and put in display (left-to-right) order."""
    return get_display(arabic_reshaper.reshape(text))


@lru_cache(maxsize=512)
def _render(text, size, colour):
    font = _font(size)
    shown = shape(text)
    x0, y0, x1, y1 = font.getbbox(shown)
    img = Image.new("RGBA", (x1 - x0 + 4, y1 - y0 + 4), (0, 0, 0, 0))
    b, g, r = colour
    ImageDraw.Draw(img).text((2 - x0, 2 - y0), shown, font=font, fill=(r, g, b, 255))
    rgba = np.asarray(img)
    bgr = rgba[:, :, 2::-1].astype(np.float32)
    alpha = rgba[:, :, 3:4].astype(np.float32) / 255
    return bgr, alpha


def text_size(text, size):
    bgr, _ = _render(text, size, (255, 255, 255))
    return bgr.shape[1], bgr.shape[0]


def put_text(frame, text, x, y, size=26, colour=(255, 255, 255), align="left"):
    """Write `text` with its top-left corner at (x, y), or top-right if align='right'.
    Parts outside the frame are cut off."""
    bgr, alpha = _render(text, size, tuple(colour))
    h, w = bgr.shape[:2]
    if align == "right":
        x -= w
    H, W = frame.shape[:2]
    fx1, fy1, fx2, fy2 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if fx1 >= fx2 or fy1 >= fy2:
        return
    sx, sy = fx1 - x, fy1 - y
    part = frame[fy1:fy2, fx1:fx2].astype(np.float32)
    b = bgr[sy:sy + fy2 - fy1, sx:sx + fx2 - fx1]
    a = alpha[sy:sy + fy2 - fy1, sx:sx + fx2 - fx1]
    frame[fy1:fy2, fx1:fx2] = (b * a + part * (1 - a)).astype(np.uint8)
