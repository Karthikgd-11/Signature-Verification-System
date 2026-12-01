from __future__ import annotations

from pathlib import Path
from typing import Iterable

import cv2
import numpy as np
from PIL import Image


def ensure_directories(paths: Iterable[Path]) -> None:
    for p in paths:
        Path(p).mkdir(parents=True, exist_ok=True)


def load_image_from_upload(upload) -> np.ndarray:
    img = Image.open(upload).convert("RGB")
    return np.array(img)


def preprocess_image(image_rgb: np.ndarray, target_width: int = 600) -> np.ndarray:
    h, w, _ = image_rgb.shape
    scale = target_width / float(w)
    new_size = (target_width, int(h * scale))
    resized = cv2.resize(image_rgb, new_size, interpolation=cv2.INTER_AREA)

    gray = cv2.cvtColor(resized, cv2.COLOR_RGB2GRAY)
    denoised = cv2.fastNlMeansDenoising(gray, h=10)

    thr = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV,
        31,
        15,
    )

    kernel = np.ones((3, 3), np.uint8)
    opened = cv2.morphologyEx(thr, cv2.MORPH_OPEN, kernel, iterations=1)
    return opened


def save_image(image: np.ndarray, path: Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(image).save(path)
