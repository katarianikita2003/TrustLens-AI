"""Image validation, normalisation and perceptual hashing."""
import io

from fastapi import HTTPException
from PIL import Image, UnidentifiedImageError

from app.core.config import settings

MAX_SIDE = 1024


def normalise_image(raw: bytes) -> bytes:
    """Validate the upload really is an image, strip EXIF (privacy), downscale, re-encode as JPEG."""
    if len(raw) > settings.MAX_IMAGE_MB * 1024 * 1024:
        raise HTTPException(413, f"Image larger than {settings.MAX_IMAGE_MB} MB.")
    try:
        Image.open(io.BytesIO(raw)).verify()
        img = Image.open(io.BytesIO(raw))
        img.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise HTTPException(400, "The uploaded file is not a valid image.")
    img = img.convert("RGB")
    img.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    img.save(out, format="JPEG", quality=85)
    return out.getvalue()


def dhash(image_bytes: bytes, size: int = 8) -> str:
    """64-bit difference hash: near-identical images (resized, recompressed) get near-identical hashes."""
    img = Image.open(io.BytesIO(image_bytes)).convert("L").resize((size + 1, size), Image.LANCZOS)
    px = list(img.tobytes())
    bits = 0
    for row in range(size):
        for col in range(size):
            left, right = px[row * (size + 1) + col], px[row * (size + 1) + col + 1]
            bits = (bits << 1) | (left > right)
    return f"{bits:016x}"


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")
