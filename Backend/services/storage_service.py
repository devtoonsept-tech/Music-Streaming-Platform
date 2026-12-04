import logging
from uuid import uuid4
from pathlib import Path

from werkzeug.utils import secure_filename

from config import Config
from database.connection import (
    get_storage,
    generate_signed_url
)


logger = logging.getLogger(__name__)


class StorageServiceError(Exception):

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ==========================================
# SUPPORTED FILE TYPES
# ==========================================

AUDIO_MIME_TYPES = {
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
    "ogg": "audio/ogg",
    "m4a": "audio/mp4",
    "aac": "audio/aac",
    "flac": "audio/flac"
}

IMAGE_MIME_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "webp": "image/webp"
}


# ==========================================
# FILE VALIDATION
# ==========================================

def validate_file(file, allowed_extensions):

    if file is None or not file.filename:
        raise StorageServiceError("No file provided")

    filename = secure_filename(file.filename)

    extension = Path(filename).suffix.lower().lstrip(".")

    if extension not in allowed_extensions:
        raise StorageServiceError(
            "Unsupported file format", 415
        )

    file.stream.seek(0, 2)
    file_size = file.stream.tell()
    file.stream.seek(0)

    if file_size == 0:
        raise StorageServiceError("File is empty")

    max_size = Config.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    if file_size > max_size:
        raise StorageServiceError(
            f"File exceeds {Config.MAX_UPLOAD_SIZE_MB} MB",
            413
        )

    return extension, file_size


# ==========================================
# GENERAL FILE UPLOAD
# ==========================================

def upload_file(
    file,
    bucket_name,
    user_id,
    allowed_extensions,
    mime_types
):

    extension, file_size = validate_file(
        file,
        allowed_extensions
    )

    file_path = f"{user_id}/{uuid4().hex}.{extension}"

    try:

        content = file.read()

        get_storage().from_(bucket_name).upload(
            path=file_path,
            file=content,
            file_options={
                "content-type": mime_types[extension],
                "upsert": "false",
                "cache-control": "3600"
            }
        )

        return {
            "bucket": bucket_name,
            "file_path": file_path,
            "file_size": file_size,
            "content_type": mime_types[extension]
        }

    except Exception as error:

        logger.error(
            "Storage upload failed: %s",
            type(error).__name__
        )

        raise StorageServiceError(
            "Unable to upload file", 503
        ) from None


# ==========================================
# MUSIC UPLOAD
# ==========================================

def upload_music(file, user_id):

    return upload_file(
        file=file,
        bucket_name=Config.MUSIC_BUCKET,
        user_id=user_id,
        allowed_extensions=Config.ALLOWED_AUDIO_EXTENSIONS,
        mime_types=AUDIO_MIME_TYPES
    )


# ==========================================
# ADVERTISEMENT UPLOAD
# ==========================================

def upload_advertisement(file, advertiser_id):

    return upload_file(
        file=file,
        bucket_name=Config.ADVERTISEMENT_BUCKET,
        user_id=advertiser_id,
        allowed_extensions=Config.ALLOWED_AUDIO_EXTENSIONS,
        mime_types=AUDIO_MIME_TYPES
    )


# ==========================================
# COVER IMAGE UPLOAD
# ==========================================

def upload_cover(file, user_id):

    return upload_file(
        file=file,
        bucket_name=Config.COVER_BUCKET,
        user_id=user_id,
        allowed_extensions=Config.ALLOWED_IMAGE_EXTENSIONS,
        mime_types=IMAGE_MIME_TYPES
    )


# ==========================================
# SIGNED URL GENERATION
# ==========================================

def get_music_url(file_path):

    try:
        return generate_signed_url(Config.MUSIC_BUCKET, file_path)
    except Exception as error:
        logger.warning("Music URL is unavailable: %s", type(error).__name__)
        raise StorageServiceError("Track audio is unavailable", 503) from None


def get_advertisement_url(file_path):

    try:
        return generate_signed_url(Config.ADVERTISEMENT_BUCKET, file_path)
    except Exception as error:
        logger.warning("Advertisement URL is unavailable: %s", type(error).__name__)
        raise StorageServiceError("Advertisement audio is unavailable", 503) from None


def get_cover_url(file_path):

    if not file_path:
        return None

    try:
        return generate_signed_url(Config.COVER_BUCKET, file_path)
    except Exception as error:
        logger.warning("Cover URL is unavailable: %s", type(error).__name__)
        return None


# ==========================================
# DELETE FILE
# ==========================================

def delete_file(bucket_name, file_path, user_id):

    allowed_buckets = {
        Config.MUSIC_BUCKET,
        Config.ADVERTISEMENT_BUCKET,
        Config.COVER_BUCKET
    }

    if bucket_name not in allowed_buckets:
        raise StorageServiceError("Invalid storage bucket")

    if not file_path:
        raise StorageServiceError("File path is required")

    if not file_path.startswith(f"{user_id}/"):
        raise StorageServiceError("Access denied", 403)

    if ".." in file_path.split("/"):
        raise StorageServiceError("Invalid file path")

    try:

        get_storage().from_(bucket_name).remove(
            [file_path]
        )

        return True

    except Exception as error:

        logger.error(
            "Storage deletion failed: %s",
            type(error).__name__
        )

        raise StorageServiceError(
            "Unable to delete file", 503
        ) from None


# ==========================================
# DELETE MUSIC
# ==========================================

def delete_music(file_path, user_id):

    return delete_file(
        Config.MUSIC_BUCKET,
        file_path,
        user_id
    )


# ==========================================
# DELETE ADVERTISEMENT
# ==========================================

def delete_advertisement(file_path, advertiser_id):

    return delete_file(
        Config.ADVERTISEMENT_BUCKET,
        file_path,
        advertiser_id
    )


# ==========================================
# DELETE COVER IMAGE
# ==========================================

def delete_cover(file_path, user_id):

    return delete_file(
        Config.COVER_BUCKET,
        file_path,
        user_id
    )
