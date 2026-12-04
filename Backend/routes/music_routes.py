from flask import Blueprint, request, jsonify

from middleware.auth_middleware import (
    require_auth,
    require_user,
    get_current_user_id
)

from services.music_service import (
    MusicServiceError,
    create_song,
    get_songs,
    get_song,
    search_songs,
    get_user_songs,
    start_playback,
    complete_playback,
    update_song,
    remove_song,
    get_listening_history
)

from services.storage_service import StorageServiceError


music_bp = Blueprint("music", __name__)


# ==========================================
# ERROR HANDLING
# ==========================================

@music_bp.errorhandler(MusicServiceError)
@music_bp.errorhandler(StorageServiceError)
def handle_music_error(error):

    return jsonify({
        "success": False,
        "message": error.message
    }), error.status_code


def get_request_data():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise MusicServiceError("Invalid JSON request")

    return data


# ==========================================
# UPLOAD MUSIC
# ==========================================

@music_bp.post("/upload")
@require_user
def upload():

    audio_file = request.files.get("audio")
    cover_file = request.files.get("cover")

    if audio_file is None or not audio_file.filename:

        raise MusicServiceError("Audio file is required")

    result = create_song(
        user_id=get_current_user_id(),
        audio_file=audio_file,
        cover_file=cover_file,
        data=request.form.to_dict()
    )

    return jsonify(result), 201


# ==========================================
# GET ALL SONGS
# ==========================================

@music_bp.get("/songs")
@require_auth
def songs():

    page = request.args.get("page", 1, type=int)
    limit = request.args.get("limit", 20, type=int)
    genre = request.args.get("genre")

    result = get_songs(
        page=page,
        limit=limit,
        genre=genre
    )

    return jsonify(result), 200


# ==========================================
# GET SINGLE SONG
# ==========================================

@music_bp.get("/songs/<song_id>")
@require_auth
def song_details(song_id):

    result = get_song(song_id)

    return jsonify(result), 200


# ==========================================
# SEARCH MUSIC
# ==========================================

@music_bp.get("/search")
@require_auth
def search():

    keyword = request.args.get("q", "").strip()

    result = search_songs(keyword)

    return jsonify(result), 200


# ==========================================
# MY UPLOADED SONGS
# ==========================================

@music_bp.get("/my-songs")
@require_user
def my_songs():

    result = get_user_songs(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# START MUSIC PLAYBACK
# ==========================================

@music_bp.post("/play/<song_id>")
@require_user
def play(song_id):

    data = get_request_data()

    result = start_playback(
        user_id=get_current_user_id(),
        song_id=song_id,
        session_id=data.get("session_id")
    )

    return jsonify(result), 200


# ==========================================
# COMPLETE MUSIC PLAYBACK
# ==========================================

@music_bp.post("/complete/<history_id>")
@require_user
def complete(history_id):

    data = get_request_data()

    result = complete_playback(
        user_id=get_current_user_id(),
        history_id=history_id,
        played_seconds=data.get("played_seconds")
    )

    return jsonify(result), 200


# ==========================================
# UPDATE SONG DETAILS
# ==========================================

@music_bp.patch("/songs/<song_id>")
@require_user
def edit_song(song_id):

    data = get_request_data()

    result = update_song(
        user_id=get_current_user_id(),
        song_id=song_id,
        data=data
    )

    return jsonify(result), 200


# ==========================================
# DELETE SONG
# ==========================================

@music_bp.delete("/songs/<song_id>")
@require_user
def delete_song(song_id):

    result = remove_song(
        user_id=get_current_user_id(),
        song_id=song_id
    )

    return jsonify(result), 200


# ==========================================
# LISTENING HISTORY
# ==========================================

@music_bp.get("/history")
@require_user
def listening_history():

    result = get_listening_history(
        get_current_user_id()
    )

    return jsonify(result), 200