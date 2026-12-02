"""Cryptographic SHA-256 and perceptual dHash helpers for duplicate detection and caching."""

from __future__ import annotations

import hashlib
import numpy as np
from PIL import Image


def compute_sha256(file_bytes: bytes) -> str:
    """Return hex SHA-256 digest of raw uploaded bytes."""
    return hashlib.sha256(file_bytes).hexdigest()


def compute_perceptual_dhash(image_rgb: np.ndarray, hash_size: int = 8) -> str:
    """Compute a 64-bit difference hash (dHash) over an RGB image array."""
    if image_rgb is None or image_rgb.size == 0:
        return "0" * 16

    pil_img = Image.fromarray(image_rgb).convert("L").resize(
        (hash_size + 1, hash_size), Image.Resampling.LANCZOS
    )
    pixels = np.asarray(pil_img, dtype=np.int16)
    diff = pixels[:, 1:] > pixels[:, :-1]
    bits = 0
    for val in diff.flatten():
        bits = (bits << 1) | int(bool(val))
    return f"{bits:0{hash_size * hash_size // 4}x}"


def hamming_distance(hash_a: str, hash_b: str) -> int:
    """Compute Hamming distance between two hex perceptual hashes."""
    if not hash_a or not hash_b or len(hash_a) != len(hash_b):
        return 64
    xor_val = int(hash_a, 16) ^ int(hash_b, 16)
    return xor_val.bit_count()
