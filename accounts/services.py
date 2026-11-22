import hashlib
import io
import os
import uuid
import warnings
from pathlib import Path

from django.conf import settings
from django.db import transaction
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers

from accounts.models import AvatarAsset, Profile
from core.audit import record_event

AVATAR_MAX_BYTES = 2 * 1024 * 1024
AVATAR_FORMATS = {
    "JPEG": ("image/jpeg", ".jpg"),
    "PNG": ("image/png", ".png"),
    "WEBP": ("image/webp", ".webp"),
}


def validate_avatar(upload):
    if upload.size <= 0 or upload.size > AVATAR_MAX_BYTES:
        raise serializers.ValidationError({"image": "Image must be between 1 byte and 2 MiB."})
    if upload.content_type not in {value[0] for value in AVATAR_FORMATS.values()}:
        raise serializers.ValidationError({"image": "Only JPEG, PNG, or WebP images are accepted."})
    payload = upload.read(AVATAR_MAX_BYTES + 1)
    if len(payload) > AVATAR_MAX_BYTES:
        raise serializers.ValidationError({"image": "Image exceeds the 2 MiB limit."})
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(payload)) as image:
                image.verify()
            with Image.open(io.BytesIO(payload)) as image:
                image_format = image.format
                image_width, image_height = image.size
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise serializers.ValidationError({"image": "Upload is not a valid image."}) from exc
    if image_format not in AVATAR_FORMATS or image_width > 4096 or image_height > 4096:
        raise serializers.ValidationError({"image": "Image format or dimensions are not supported."})
    content_type, extension = AVATAR_FORMATS[image_format]
    if content_type != upload.content_type:
        raise serializers.ValidationError({"image": "Image content does not match its declared type."})
    return payload, content_type, extension


def private_avatar_path(storage_name):
    root = (Path(settings.MEDIA_ROOT) / "avatars").resolve()
    path = (root / storage_name).resolve()
    if path.parent != root or not path.name.startswith(storage_name.split(".")[0]):
        raise ValueError("Invalid private asset reference.")
    return path


def replace_avatar(*, user, payload, content_type, extension):
    profile, _ = Profile.objects.get_or_create(user=user)
    storage_name = f"{uuid.uuid4().hex}{extension}"
    path = private_avatar_path(storage_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary_path.open("xb") as file_obj:
            file_obj.write(payload)
        os.replace(temporary_path, path)
        old_storage_name = None
        with transaction.atomic():
            asset, created = AvatarAsset.objects.select_for_update().get_or_create(
                profile=profile,
                defaults={
                    "storage_name": storage_name,
                    "content_type": content_type,
                    "byte_size": len(payload),
                    "sha256": hashlib.sha256(payload).hexdigest(),
                },
            )
            if not created:
                old_storage_name = asset.storage_name
                asset.storage_name = storage_name
                asset.content_type = content_type
                asset.byte_size = len(payload)
                asset.sha256 = hashlib.sha256(payload).hexdigest()
                asset.save(
                    update_fields=["storage_name", "content_type", "byte_size", "sha256", "created_at"]
                )
            record_event(actor=user, action="avatar_replaced", target=asset)
            if old_storage_name:
                transaction.on_commit(lambda: private_avatar_path(old_storage_name).unlink(missing_ok=True))
        return asset
    except Exception:
        path.unlink(missing_ok=True)
        raise
    finally:
        temporary_path.unlink(missing_ok=True)
