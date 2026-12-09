from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from PIL import Image, UnidentifiedImageError

UPLOAD_DIR = Path("uploads/avatars")
MAX_MB = 5
MAX_BYTES = MAX_MB * 1024 * 1024


class ImageError(ValueError):
    def __init__(self, message: str, code: str):
        super().__init__(message)
        self.code = code


def save_avatar(file: UploadFile) -> str:
    """Validate, resize and write a JPG. Returns the file name."""
    data = file.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ImageError(f"Image must be smaller than {MAX_MB} MB", f"image_too_large_max_{MAX_MB}")

    try:
        img = Image.open(BytesIO(data))
        img.load()                       # forces a full decode, so broken files fail here
    except (UnidentifiedImageError, OSError):
        raise ImageError("File is not a valid image", "image_invalid")

    img = img.convert("RGB")             # JPEG has no alpha channel
    img.thumbnail((512, 512))            # keeps the ratio, never enlarges

    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{uuid4().hex}.jpg"          # random name: no user input in the path
    img.save(UPLOAD_DIR / name, "JPEG", quality=85)
    return name


def delete_avatar(name: str | None) -> None:
    if name:
        (UPLOAD_DIR / Path(name).name).unlink(missing_ok=True)   # .name strips any folder part