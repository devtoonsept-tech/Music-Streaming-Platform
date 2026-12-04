from flask import Blueprint, request, jsonify

from middleware.auth_middleware import (
    require_user,
    get_current_user_id
)

from services.ad_service import (
    AdServiceError,
    get_listener_coin_balance,
    get_next_ad,
    complete_ad,
    cancel_ad
)

from services.storage_service import StorageServiceError


ad_bp = Blueprint("ads", __name__)


# ==========================================
# ERROR HANDLING
# ==========================================

@ad_bp.errorhandler(AdServiceError)
@ad_bp.errorhandler(StorageServiceError)
def handle_ad_error(error):

    return jsonify({
        "success": False,
        "message": error.message
    }), error.status_code


def get_request_data():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise AdServiceError("Invalid JSON request")

    return data


@ad_bp.get("/rewards")
@require_user
def listener_rewards():
    return jsonify({
        "success": True,
        "data": {"coin_balance": get_listener_coin_balance(get_current_user_id())}
    })


# ==========================================
# GET NEXT ADVERTISEMENT
# ==========================================

@ad_bp.post("/next")
@require_user
def next_advertisement():

    data = get_request_data()

    session_id = data.get("session_id")

    if not session_id:
        raise AdServiceError("Session ID is required")

    result = get_next_ad(
        user_id=get_current_user_id(),
        session_id=session_id
    )

    return jsonify(result), 200


# ==========================================
# COMPLETE ADVERTISEMENT PLAYBACK
# ==========================================

@ad_bp.post("/complete/<impression_id>")
@require_user
def complete_advertisement(impression_id):

    data = get_request_data()

    result = complete_ad(
        user_id=get_current_user_id(),
        impression_id=impression_id,
        played_seconds=data.get("played_seconds")
    )

    return jsonify(result), 200


# ==========================================
# CANCEL FAILED ADVERTISEMENT PLAYBACK
# ==========================================

@ad_bp.post("/cancel/<impression_id>")
@require_user
def cancel_advertisement(impression_id):

    result = cancel_ad(
        user_id=get_current_user_id(),
        impression_id=impression_id
    )

    return jsonify(result), 200
