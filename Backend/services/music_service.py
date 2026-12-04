
import logging

from uuid import UUID, uuid4
from datetime import datetime, timezone

from config import Config
from database.connection import get_db

from services.storage_service import (
    upload_music,
    upload_cover,
    get_music_url,
    get_cover_url,
    delete_music,
    delete_cover
)


logger = logging.getLogger(__name__)


class MusicServiceError(Exception):

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ==========================================
# VALIDATION
# ==========================================

def validate_uuid(value):

    try:
        return str(UUID(str(value)))

    except (ValueError, TypeError, AttributeError):
        raise MusicServiceError("Invalid ID")


def validate_text(value, field, required=False):

    if value is None:
        value = ""

    if not isinstance(value, str):
        raise MusicServiceError(f"Invalid {field}")

    value = value.strip()

    if required and not value:
        raise MusicServiceError(f"{field} is required")

    if len(value) > 200:
        raise MusicServiceError(f"{field} is too long")

    return value or None


# ==========================================
# PYTHON 3.10 TIMESTAMP FIX
# ==========================================

def parse_timestamp(value):

    if isinstance(value, datetime):
        parsed = value

    elif isinstance(value, str):

        timestamp = value.strip().replace("Z", "+00:00")
        timestamp = timestamp.replace(" ", "T", 1)

        parsed = None

        formats = [
            "%Y-%m-%dT%H:%M:%S.%f%z",
            "%Y-%m-%dT%H:%M:%S%z",
            "%Y-%m-%dT%H:%M:%S.%f",
            "%Y-%m-%dT%H:%M:%S"
        ]

        for date_format in formats:

            try:
                parsed = datetime.strptime(
                    timestamp,
                    date_format
                )
                break

            except ValueError:
                continue

        if parsed is None:

            logger.error("Invalid database timestamp")

            raise MusicServiceError(
                "Invalid playback timestamp", 500
            )

    else:
        raise MusicServiceError(
            "Playback timestamp missing", 500
        )

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


# ==========================================
# SERIALIZE SONG
# ==========================================

def serialize_song(song, include_audio=False):

    data = dict(song)

    audio_path = data.pop("audio_path", None)
    cover_path = data.pop("cover_path", None)

    data["cover_url"] = (
        get_cover_url(cover_path)
        if cover_path else None
    )

    if include_audio and audio_path:
        data["audio_url"] = get_music_url(audio_path)

    return data


# ==========================================
# UPLOAD SONG
# ==========================================

def create_song(user_id, audio_file, cover_file, data):

    user_id = validate_uuid(user_id)

    title = validate_text(
        data.get("title"), "Title", True
    )

    artist = validate_text(
        data.get("artist"), "Artist", True
    )

    album = validate_text(data.get("album"), "Album")
    genre = validate_text(data.get("genre"), "Genre")

    description = validate_text(
        data.get("description"), "Description"
    )

    try:

        duration = int(data.get("duration", 0))

        if duration <= 0:
            raise ValueError

    except (ValueError, TypeError, OverflowError):

        raise MusicServiceError("Invalid song duration")

    audio_path = None
    cover_path = None

    try:

        audio = upload_music(audio_file, user_id)
        audio_path = audio["file_path"]

        if cover_file and cover_file.filename:

            cover = upload_cover(cover_file, user_id)
            cover_path = cover["file_path"]

        song_data = {
            "id": str(uuid4()),
            "uploaded_by": user_id,
            "title": title,
            "artist": artist,
            "album": album,
            "genre": genre,
            "description": description,
            "audio_path": audio_path,
            "cover_path": cover_path,
            "duration": duration,
            "play_count": 0,
            "is_active": True
        }

        response = (
            get_db()
            .table("songs")
            .insert(song_data)
            .execute()
        )

        if not response.data:

            raise MusicServiceError(
                "Song creation failed", 500
            )

    except Exception:

        try:
            if audio_path:
                delete_music(audio_path, user_id)

        except Exception:
            logger.warning("Audio cleanup failed")

        try:
            if cover_path:
                delete_cover(cover_path, user_id)

        except Exception:
            logger.warning("Cover cleanup failed")

        raise

    return {
        "success": True,
        "message": "Song uploaded successfully",
        "data": serialize_song(response.data[0])
    }


# ==========================================
# GET ALL COMMUNITY SONGS
# ==========================================

def get_songs(page=1, limit=20, genre=None):

    page = max(1, int(page))
    limit = min(50, max(1, int(limit)))

    start = (page - 1) * limit
    end = start + limit - 1

    query = (
        get_db()
        .table("songs")
        .select("*", count="exact")
        .eq("is_active", True)
    )

    if genre:
        query = query.eq("genre", genre)

    response = (
        query
        .order("created_at", desc=True)
        .range(start, end)
        .execute()
    )

    total = response.count or 0

    return {
        "success": True,
        "data": [
            serialize_song(song)
            for song in response.data
        ],
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit
        }
    }


# ==========================================
# GET SINGLE SONG
# ==========================================

def get_song_record(song_id):

    song_id = validate_uuid(song_id)

    response = (
        get_db()
        .table("songs")
        .select("*")
        .eq("id", song_id)
        .eq("is_active", True)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise MusicServiceError("Song not found", 404)

    return response.data[0]


def get_song(song_id):

    return {
        "success": True,
        "data": serialize_song(
            get_song_record(song_id)
        )
    }


# ==========================================
# SEARCH SONGS
# ==========================================

def search_songs(keyword):

    if not isinstance(keyword, str) or not keyword.strip():

        raise MusicServiceError(
            "Search keyword is required"
        )

    keyword = keyword.strip()[:100]

    results = {}

    for field in ("title", "artist", "album"):

        response = (
            get_db()
            .table("songs")
            .select("*")
            .eq("is_active", True)
            .ilike(field, f"%{keyword}%")
            .limit(30)
            .execute()
        )

        for song in response.data:
            results[song["id"]] = song

    return {
        "success": True,
        "data": [
            serialize_song(song)
            for song in list(results.values())[:50]
        ]
    }


# ==========================================
# MY UPLOADED SONGS
# ==========================================

def get_user_songs(user_id):

    user_id = validate_uuid(user_id)

    response = (
        get_db()
        .table("songs")
        .select("*")
        .eq("uploaded_by", user_id)
        .eq("is_active", True)
        .order("created_at", desc=True)
        .execute()
    )

    return {
        "success": True,
        "data": [
            serialize_song(song)
            for song in response.data
        ]
    }


# ==========================================
# START PLAYBACK
# ==========================================

def start_playback(user_id, song_id, session_id=None):

    user_id = validate_uuid(user_id)

    song = get_song_record(song_id)

    session_id = (
        validate_uuid(session_id)
        if session_id else str(uuid4())
    )

    audio_url = get_music_url(song["audio_path"])

    history_id = str(uuid4())

    (
        get_db()
        .table("listening_history")
        .insert({
            "id": history_id,
            "user_id": user_id,
            "song_id": song["id"],
            "session_id": session_id,
            "completed": False,
            "played_seconds": 0
        })
        .execute()
    )

    logger.info(
        "MUSIC STARTED | Title: %s",
        song["title"]
    )

    return {
        "success": True,
        "data": {
            "song": serialize_song(song),
            "audio_url": audio_url,
            "history_id": history_id,
            "session_id": session_id
        }
    }


# ==========================================
# COUNT LISTENED SONGS
# ==========================================

def get_completed_song_count(user_id, session_id):

    user_id = validate_uuid(user_id)
    session_id = validate_uuid(session_id)

    response = (
        get_db()
        .table("listening_history")
        .select("id", count="exact")
        .eq("user_id", user_id)
        .eq("session_id", session_id)
        .eq("completed", True)
        .limit(1)
        .execute()
    )

    return response.count or 0


# ==========================================
# LISTENED TRACKING
# MINIMUM ONE SECOND
# ==========================================

def complete_playback(
    user_id,
    history_id,
    played_seconds
):

    user_id = validate_uuid(user_id)
    history_id = validate_uuid(history_id)

    try:

        played_seconds = int(played_seconds)

        if played_seconds < 0:
            raise ValueError

    except (TypeError, ValueError, OverflowError):

        raise MusicServiceError(
            "Invalid playback duration"
        )

    db = get_db()

    response = (
        db.table("listening_history")
        .select("*")
        .eq("id", history_id)
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )

    if not response.data:

        raise MusicServiceError(
            "Playback record not found", 404
        )

    history = response.data[0]

    already_listened = bool(history["completed"])

    if not already_listened:

        started_at = parse_timestamp(
            history["played_at"]
        )

        elapsed_seconds = (
            datetime.now(timezone.utc) - started_at
        ).total_seconds()

        if played_seconds < 1 or elapsed_seconds < 1:

            raise MusicServiceError(
                "Listen for at least one second"
            )

        actual_seconds = max(
            1,
            min(
                played_seconds,
                int(elapsed_seconds)
            )
        )

        updated = (
            db.table("listening_history")
            .update({
                "completed": True,
                "played_seconds": actual_seconds,
                "completed_at": datetime.now(
                    timezone.utc
                ).isoformat()
            })
            .eq("id", history_id)
            .eq("user_id", user_id)
            .eq("completed", False)
            .execute()
        )

        already_listened = not bool(updated.data)

    # Get total listened tracks for current session

    listened_count = get_completed_song_count(
        user_id,
        history["session_id"]
    )

    songs_per_ad = Config.SONGS_PER_AD

    advertisement_required = (
        listened_count > 0
        and listened_count % songs_per_ad == 0
    )

    logger.info(
        "TRACK LISTENED | Count: %s | Ad required: %s",
        listened_count,
        advertisement_required
    )

    return {
        "success": True,
        "message": "Track listened successfully",
        "already_completed": already_listened,
        "data": {
            "session_id": history["session_id"],
            "completed_songs": listened_count,
            "listened_songs": listened_count,
            "songs_per_ad": songs_per_ad,
            "advertisement_required":
                advertisement_required
        }
    }


# ==========================================
# UPDATE SONG
# ==========================================

def update_song(user_id, song_id, data):

    user_id = validate_uuid(user_id)
    song_id = validate_uuid(song_id)

    song = get_song_record(song_id)

    if str(song["uploaded_by"]) != user_id:

        raise MusicServiceError(
            "Access denied", 403
        )

    updates = {}

    for field in (
        "title",
        "artist",
        "album",
        "genre",
        "description"
    ):

        if field in data:

            updates[field] = validate_text(
                data[field],
                field,
                required=field in ("title", "artist")
            )

    if not updates:

        raise MusicServiceError(
            "No valid fields provided"
        )

    response = (
        get_db()
        .table("songs")
        .update(updates)
        .eq("id", song_id)
        .eq("uploaded_by", user_id)
        .execute()
    )

    if not response.data:

        raise MusicServiceError(
            "Unable to update song", 404
        )

    return {
        "success": True,
        "message": "Song updated successfully",
        "data": serialize_song(response.data[0])
    }


# ==========================================
# REMOVE SONG
# ==========================================

def remove_song(user_id, song_id):

    user_id = validate_uuid(user_id)
    song_id = validate_uuid(song_id)

    song = get_song_record(song_id)

    if str(song["uploaded_by"]) != user_id:

        raise MusicServiceError(
            "Access denied", 403
        )

    (
        get_db()
        .table("songs")
        .update({"is_active": False})
        .eq("id", song_id)
        .eq("uploaded_by", user_id)
        .execute()
    )

    return {
        "success": True,
        "message": "Song deleted successfully"
    }


# ==========================================
# RECENTLY LISTENED SONGS
# ==========================================

def get_listening_history(user_id):

    user_id = validate_uuid(user_id)

    response = (
        get_db()
        .table("listening_history")
        .select(
            "*, songs(id, title, artist, cover_path)"
        )
        .eq("user_id", user_id)
        .eq("completed", True)
        .order("played_at", desc=True)
        .limit(50)
        .execute()
    )

    for item in response.data:

        item["status"] = "listened"

        song = item.get("songs")

        if song:

            song["cover_url"] = get_cover_url(
                song.pop("cover_path", None)
            )

    return {
        "success": True,
        "data": response.data
    }
