from flask import Blueprint, request, jsonify

from middleware.auth_middleware import (
    require_advertiser,
    get_current_user_id
)

from services.advertiser_service import (
    AdvertiserServiceError,
    create_advertisement,
    get_advertisements,
    get_advertisement,
    update_advertisement,
    update_ad_status,
    get_dashboard,
    get_ad_statistics
)

from services.storage_service import StorageServiceError
from services.auth_service import AuthServiceError


advertiser_bp = Blueprint("advertiser", __name__)


# ==========================================
# ERROR HANDLING
# ==========================================

@advertiser_bp.errorhandler(AdvertiserServiceError)
@advertiser_bp.errorhandler(StorageServiceError)
@advertiser_bp.errorhandler(AuthServiceError)
def handle_advertiser_error(error):

    return jsonify({
        "success": False,
        "message": error.message
    }), error.status_code


def get_request_data():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise AdvertiserServiceError(
            "Invalid JSON request"
        )

    return data


# ==========================================
# ADVERTISER DASHBOARD
# ==========================================

@advertiser_bp.get("/dashboard")
@require_advertiser
def dashboard():

    result = get_dashboard(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# CREATE ADVERTISEMENT
# ==========================================

@advertiser_bp.post("/ads/upload")
@require_advertiser
def upload_ad():

    audio_file = request.files.get("audio")

    if audio_file is None or not audio_file.filename:

        raise AdvertiserServiceError(
            "Advertisement audio file is required"
        )

    result = create_advertisement(
        advertiser_id=get_current_user_id(),
        audio_file=audio_file,
        data=request.form.to_dict()
    )

    return jsonify(result), 201


# ==========================================
# GET ALL ADVERTISEMENTS
# ==========================================

@advertiser_bp.get("/ads")
@require_advertiser
def advertisements():

    result = get_advertisements(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# GET SINGLE ADVERTISEMENT
# ==========================================

@advertiser_bp.get("/ads/<ad_id>")
@require_advertiser
def advertisement_details(ad_id):

    result = get_advertisement(
        advertiser_id=get_current_user_id(),
        ad_id=ad_id
    )

    return jsonify(result), 200


# ==========================================
# UPDATE ADVERTISEMENT
# ==========================================

@advertiser_bp.patch("/ads/<ad_id>")
@require_advertiser
def edit_advertisement(ad_id):

    data = get_request_data()

    result = update_advertisement(
        advertiser_id=get_current_user_id(),
        ad_id=ad_id,
        data=data
    )

    return jsonify(result), 200


# ==========================================
# UPDATE ADVERTISEMENT STATUS
# ==========================================

@advertiser_bp.patch("/ads/<ad_id>/status")
@require_advertiser
def change_status(ad_id):

    data = get_request_data()

    result = update_ad_status(
        advertiser_id=get_current_user_id(),
        ad_id=ad_id,
        status=data.get("status")
    )

    return jsonify(result), 200


# ==========================================
# PAUSE ADVERTISEMENT
# ==========================================

@advertiser_bp.post("/ads/<ad_id>/pause")
@require_advertiser
def pause_advertisement(ad_id):

    result = update_ad_status(
        advertiser_id=get_current_user_id(),
        ad_id=ad_id,
        status="paused"
    )

    return jsonify(result), 200


# ==========================================
# ACTIVATE ADVERTISEMENT
# ==========================================

@advertiser_bp.post("/ads/<ad_id>/activate")
@require_advertiser
def activate_advertisement(ad_id):

    result = update_ad_status(
        advertiser_id=get_current_user_id(),
        ad_id=ad_id,
        status="active"
    )

    return jsonify(result), 200


# ==========================================
# ADVERTISEMENT STATISTICS
# ==========================================

@advertiser_bp.get("/ads/<ad_id>/statistics")
@require_advertiser
def advertisement_statistics(ad_id):

    result = get_ad_statistics(
        advertiser_id=get_current_user_id(),
        ad_id=ad_id
    )

    return jsonify(result), 200