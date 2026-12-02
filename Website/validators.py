import os
import uuid
from PIL import Image

MAX_IMAGE_MB = 5
MAX_VIDEO_MB = 50
IMAGE_TYPES = {'JPEG', 'PNG', 'GIF', 'WEBP'}
VIDEO_EXT = {'.mp4', '.webm', '.mov'}


def validate_image(f):
    if f.size > MAX_IMAGE_MB * 1024 * 1024:
        raise ValueError("Image is too large (max 5 MB).")
    try:
        img = Image.open(f)
        img_format = img.format
        if img_format not in IMAGE_TYPES:
            raise ValueError("Unsupported image type.")
        img.verify()
    except ValueError:
        raise
    except Exception:
        raise ValueError("Invalid image file.")
    f.seek(0)
    f.name = f"{uuid.uuid4().hex}.{img_format.lower()}"


def validate_video(f):
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in VIDEO_EXT or not f.content_type.startswith("video/"):
        raise ValueError("Unsupported video type.")
    if f.size > MAX_VIDEO_MB * 1024 * 1024:
        raise ValueError("Video is too large (max 50 MB).")
    f.name = f"{uuid.uuid4().hex}{ext}"