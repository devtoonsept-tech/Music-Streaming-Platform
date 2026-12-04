from flask import Blueprint, request, jsonify

from config import Config

from services.auth_service import (
    AuthServiceError,
    register_user,
    register_advertiser,
    login_user,
    refresh_session,
    verify_email,
    resend_verification,
    get_account_details,
    update_profile,
    update_location,
    logout_user
)

from middleware.auth_middleware import (
    require_auth,
    get_current_user_id,
    extract_token
)


auth_bp = Blueprint("auth", __name__)


# ==========================================
# ERROR HANDLING
# ==========================================

@auth_bp.errorhandler(AuthServiceError)
def handle_auth_service_error(error):
    return jsonify(error.to_dict()), error.status_code


def get_request_data():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        raise AuthServiceError(
            "Invalid JSON request",
            "INVALID_REQUEST",
            400
        )

    return data


# ==========================================
# USER REGISTRATION
# ==========================================

@auth_bp.post("/register")
def register():

    data = get_request_data()

    result = register_user(
        full_name=data.get("full_name"),
        email=data.get("email"),
        password=data.get("password"),
        role=data.get("role", Config.USER_ROLE)
    )

    return jsonify(result), 201


# ==========================================
# ADVERTISER REGISTRATION
# ==========================================

@auth_bp.post("/register/advertiser")
def advertiser_register():

    data = get_request_data()

    result = register_advertiser(
        full_name=data.get("full_name"),
        email=data.get("email"),
        password=data.get("password")
    )

    return jsonify(result), 201


# ==========================================
# LOGIN
# ==========================================

@auth_bp.post("/login")
def login():

    data = get_request_data()

    result = login_user(
        email=data.get("email"),
        password=data.get("password")
    )

    return jsonify(result), 200


# ==========================================
# EMAIL VERIFICATION
# ==========================================

@auth_bp.post("/verify-email")
def verify():

    data = get_request_data()

    result = verify_email(
        email=data.get("email"),
        token=data.get("token")
    )

    return jsonify(result), 200


# ==========================================
# RESEND VERIFICATION
# ==========================================

@auth_bp.post("/resend-verification")
def resend():

    data = get_request_data()

    result = resend_verification(
        email=data.get("email")
    )

    return jsonify(result), 200


# ==========================================
# REFRESH TOKEN
# ==========================================

@auth_bp.post("/refresh")
def refresh():

    data = get_request_data()

    result = refresh_session(
        refresh_token=data.get("refresh_token")
    )

    return jsonify(result), 200


# ==========================================
# GET CURRENT PROFILE
# ==========================================

@auth_bp.get("/profile")
@require_auth
def profile():

    result = get_account_details(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# UPDATE PROFILE
# ==========================================

@auth_bp.patch("/profile")
@require_auth
def profile_update():

    data = get_request_data()

    result = update_profile(
        user_id=get_current_user_id(),
        data=data
    )

    return jsonify(result), 200


# ==========================================
# UPDATE LOCATION
# ==========================================

@auth_bp.put("/location")
@require_auth
def location_update():

    data = get_request_data()

    result = update_location(
        user_id=get_current_user_id(),
        country=data.get(
            "country",
            Config.DEFAULT_COUNTRY
        ),
        state=data.get("state"),
        city=data.get("city"),
        area=data.get("area")
    )

    return jsonify(result), 200


# ==========================================
# LOGOUT
# ==========================================

@auth_bp.post("/logout")
@require_auth
def logout():

    result = logout_user(
        access_token=extract_token()
    )

    return jsonify(result), 200