"""Upload validation (type, size, real image content) and WebP thumbnails."""
import io
import os

from django.conf import settings
from django.core.files.base import ContentFile
from PIL import Image, UnidentifiedImageError
from rest_framework.exceptions import ValidationError

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}
DOC_EXT = IMAGE_EXT | {".pdf"}
SHEET_EXT = {".csv", ".xlsx", ".dat", ".txt"}


def validate_upload(f, allowed=IMAGE_EXT, max_mb=None):
    max_mb = max_mb or settings.MAX_UPLOAD_MB
    if f is None:
        raise ValidationError({"file": "No file uploaded."})
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in allowed:
        raise ValidationError({"file": f"File type {ext or '?'} not allowed. Allowed: {', '.join(sorted(allowed))}"})
    if f.size > max_mb * 1024 * 1024:
        raise ValidationError({"file": f"File too large (max {max_mb} MB)."})
    if ext in IMAGE_EXT:
        try:
            pos = f.tell()
            img = Image.open(f)
            img.verify()
            f.seek(pos)
        except (UnidentifiedImageError, OSError, SyntaxError):
            raise ValidationError({"file": "File is not a valid image."})
    elif ext == ".pdf":
        head = f.read(5)
        f.seek(0)
        if head != b"%PDF-":
            raise ValidationError({"file": "File is not a valid PDF."})
    return ext


def make_webp_thumb(f, size=480):
    """Return ContentFile (webp) or None."""
    try:
        f.seek(0)
        img = Image.open(f)
        img = img.convert("RGBA" if img.mode in ("RGBA", "LA", "P") else "RGB")
        img.thumbnail((size, size))
        out = io.BytesIO()
        img.save(out, "WEBP", quality=80)
        f.seek(0)
        base = os.path.splitext(os.path.basename(f.name))[0][:60]
        return ContentFile(out.getvalue(), name=f"{base}.webp")
    except Exception:  # thumbnail is optional
        return None
