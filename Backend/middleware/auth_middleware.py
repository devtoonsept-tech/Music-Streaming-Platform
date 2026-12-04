
import logging
from functools import wraps

from flask import request, jsonify, g, abort
from supabase_auth.errors import AuthApiError

from config import Config
from database.connection import (
    get_db,
    get_auth_client
)


logger = logging.getLogger(__name__)


# ==========================================
# STANDARD ERROR RESPONSE
# ==========================================

def error_response(message, error_code, status_code):

    return jsonify({
        "success": False,
        "error": error_code,
        "message": message
    }), status_code


# ==========================================
# EXTRACT ACCESS TOKEN
# ==========================================

def extract_token():

    authorization = request.headers.get(
        "Authorization", ""
    ).strip()

    if not authorization:
        return None

    parts = authorization.split()

    if len(parts) != 2:
        return None

    if parts[0].lower() != "bearer":
        return None

    token = parts[1].strip()

    if not token:
        return None

    return token


# ==========================================
# GET USER PROFILE
# ==========================================

def get_user_profile(user_id):

    response = (
        get_db()
        .table("profiles")
        .select(
            "id, full_name, email, role, "
            "country, state, city, area, created_at"
        )
        .eq("id", str(user_id))
        .limit(1)
        .execute()
    )

    if not response.data:
        return None

    return response.data[0]


# ==========================================
# VERIFY USER ACCESS TOKEN
# ==========================================

def verify_token(token):

    auth_client = get_auth_client()

    response = auth_client.auth.get_user(token)

    if response is None or response.user is None:
        return None

    return response.user


# ==========================================
# AUTHENTICATE CURRENT REQUEST
# ==========================================

def authenticate_request():

    # Avoid repeated authentication within
    # the same Flask request.

    if getattr(g, "authenticated", False):
        return None

    token = extract_token()

    if not token:

        return error_response(
            "A valid Bearer access token is required",
            "MISSING_TOKEN",
            401
        )

    # --------------------------------------
    # VERIFY ACCESS TOKEN WITH SUPABASE
    # --------------------------------------

    try:

        auth_user = verify_token(token)

    except AuthApiError as error:

        try:
            status = int(error.status)
        except (AttributeError, TypeError, ValueError):
            status = 500

        if status in (400, 401, 403, 404, 422):

            return error_response(
                "Invalid or expired access token",
                "INVALID_TOKEN",
                401
            )

        if status == 429:

            return error_response(
                "Too many authentication requests",
                "RATE_LIMIT_EXCEEDED",
                429
            )

        return error_response(
            "Authentication service unavailable",
            "AUTH_SERVICE_UNAVAILABLE",
            503
        )

    except Exception as error:

        logger.error(
            "Authentication failed: %s",
            type(error).__name__
        )

        return error_response(
            "Authentication service unavailable",
            "AUTH_SERVICE_UNAVAILABLE",
            503
        )

    if auth_user is None:

        return error_response(
            "Invalid or expired access token",
            "INVALID_TOKEN",
            401
        )

    # --------------------------------------
    # FETCH DATABASE PROFILE
    # --------------------------------------

    try:

        profile = get_user_profile(auth_user.id)

    except Exception as error:

        logger.error(
            "Profile lookup failed: %s",
            type(error).__name__
        )

        return error_response(
            "Unable to retrieve user profile",
            "DATABASE_ERROR",
            503
        )

    if profile is None:

        return error_response(
            "User profile does not exist",
            "PROFILE_NOT_FOUND",
            403
        )

    # --------------------------------------
    # VALIDATE USER ROLE
    # --------------------------------------

    role = profile.get("role")

    if role not in Config.ALLOWED_ROLES:

        return error_response(
            "Invalid account role",
            "INVALID_ROLE",
            403
        )

    # --------------------------------------
    # STORE AUTHENTICATED REQUEST CONTEXT
    # --------------------------------------

    g.authenticated = True

    g.user_id = str(auth_user.id)
    g.user_email = auth_user.email

    g.user_role = role
    g.user_profile = profile

    g.auth_user = auth_user

    return None


# ==========================================
# GENERAL AUTHENTICATION DECORATOR
# ==========================================

def require_auth(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        authentication_error = authenticate_request()

        if authentication_error is not None:
            return authentication_error

        return function(*args, **kwargs)

    return wrapper


# ==========================================
# ROLE-BASED AUTHORIZATION
# ==========================================

def require_role(*allowed_roles):

    if not allowed_roles:

        raise ValueError(
            "At least one role must be specified"
        )

    invalid_roles = (
        set(allowed_roles) - Config.ALLOWED_ROLES
    )

    if invalid_roles:

        raise ValueError(
            "Invalid roles: "
            + ", ".join(sorted(invalid_roles))
        )

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            authentication_error = authenticate_request()

            if authentication_error is not None:
                return authentication_error

            if g.user_role not in allowed_roles:

                return error_response(
                    "You do not have permission "
                    "to access this resource",
                    "ACCESS_DENIED",
                    403
                )

            return function(*args, **kwargs)

        return wrapper

    return decorator


# ==========================================
# USER-ONLY AUTHENTICATION
# ==========================================

def require_user(function):

    return require_role(
        Config.USER_ROLE
    )(function)


# ==========================================
# ADVERTISER-ONLY AUTHENTICATION
# ==========================================

def require_advertiser(function):

    return require_role(
        Config.ADVERTISER_ROLE
    )(function)


# ==========================================
# GET CURRENT AUTHENTICATED USER
# ==========================================

def get_current_user():

    return getattr(g, "user_profile", None)


def get_current_user_id():

    return getattr(g, "user_id", None)


def get_current_user_role():

    return getattr(g, "user_role", None)


def get_current_user_email():

    return getattr(g, "user_email", None)


# ==========================================
# ACCOUNT ROLE HELPERS
# ==========================================

def is_user():

    return (
        getattr(g, "user_role", None)
        == Config.USER_ROLE
    )


def is_advertiser():

    return (
        getattr(g, "user_role", None)
        == Config.ADVERTISER_ROLE
    )


# ==========================================
# RESOURCE OWNERSHIP VERIFICATION
# ==========================================

def is_resource_owner(owner_id):

    current_user_id = get_current_user_id()

    if current_user_id is None or owner_id is None:
        return False

    return str(current_user_id) == str(owner_id)


def require_ownership(owner_id):

    if not is_resource_owner(owner_id):

        abort(
            403,
            description="You do not own this resource"
        )

    return True


# ==========================================
# GET CURRENT USER LOCATION
# ==========================================

def get_current_user_location():

    profile = get_current_user()

    if profile is None:
        return None

    return {
        "country": (
            profile.get("country")
            or Config.DEFAULT_COUNTRY
        ),
        "state": profile.get("state"),
        "city": profile.get("city"),
        "area": profile.get("area")
    }
