
import re
import logging

from functools import wraps

from supabase_auth.errors import AuthApiError

from config import Config
from database.connection import (
    get_db,
    get_auth_client
)
from services.location_service import normalize_city, normalize_country


logger = logging.getLogger(__name__)


# ==========================================
# CUSTOM AUTHENTICATION ERROR
# ==========================================

class AuthServiceError(Exception):

    def __init__(
        self,
        message,
        error_code="AUTH_ERROR",
        status_code=400
    ):
        super().__init__(message)

        self.message = message
        self.error_code = error_code
        self.status_code = status_code

    def to_dict(self):

        return {
            "success": False,
            "error": self.error_code,
            "message": self.message
        }


# ==========================================
# CENTRALIZED AUTH ERROR HANDLING
# ==========================================

def handle_auth_errors(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        try:
            return function(*args, **kwargs)

        except AuthServiceError:
            raise

        except AuthApiError as error:

            code = getattr(error, "code", None)

            try:
                status = int(error.status)
            except (AttributeError, TypeError, ValueError):
                status = 500

            if code == "email_not_confirmed":

                raise AuthServiceError(
                    "Please verify your email before login",
                    "EMAIL_NOT_VERIFIED",
                    403
                ) from None

            if code in (
                "invalid_credentials",
                "refresh_token_not_found",
                "refresh_token_already_used",
                "bad_jwt",
                "session_not_found"
            ):

                raise AuthServiceError(
                    "Invalid credentials or expired session",
                    "INVALID_CREDENTIALS",
                    401
                ) from None

            if code == "otp_expired":

                raise AuthServiceError(
                    "Verification code is invalid or expired",
                    "OTP_EXPIRED",
                    400
                ) from None

            if code == "weak_password":

                raise AuthServiceError(
                    "Please choose a stronger password",
                    "WEAK_PASSWORD",
                    400
                ) from None

            if status == 429:

                raise AuthServiceError(
                    "Too many requests. Please try again later",
                    "RATE_LIMIT_EXCEEDED",
                    429
                ) from None

            if status in (401, 403):

                raise AuthServiceError(
                    "Authentication failed",
                    "AUTHENTICATION_FAILED",
                    401
                ) from None

            if status in (400, 409, 422):

                raise AuthServiceError(
                    "Unable to complete authentication request",
                    "AUTH_REQUEST_FAILED",
                    400
                ) from None

            logger.error(
                "Supabase Auth error: %s",
                type(error).__name__
            )

            raise AuthServiceError(
                "Authentication service unavailable",
                "AUTH_SERVICE_UNAVAILABLE",
                503
            ) from None

        except Exception as error:

            logger.error(
                "Auth service failure: %s",
                type(error).__name__
            )

            raise AuthServiceError(
                "Authentication service temporarily unavailable",
                "AUTH_SERVICE_ERROR",
                503
            ) from None

    return wrapper


# ==========================================
# EMAIL VALIDATION
# ==========================================

def validate_email(email):

    if not isinstance(email, str):

        raise AuthServiceError(
            "Email address is required",
            "INVALID_EMAIL"
        )

    email = email.strip().lower()

    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    if len(email) > 254 or not re.fullmatch(pattern, email):

        raise AuthServiceError(
            "Please enter a valid email address",
            "INVALID_EMAIL"
        )

    return email


# ==========================================
# PASSWORD VALIDATION
# ==========================================

def validate_password(password):

    if not isinstance(password, str):

        raise AuthServiceError(
            "Password is required",
            "INVALID_PASSWORD"
        )

    if len(password) < 8:

        raise AuthServiceError(
            "Password must contain at least 8 characters",
            "WEAK_PASSWORD"
        )

    if len(password.encode("utf-8")) > 72:

        raise AuthServiceError(
            "Password exceeds the supported length",
            "INVALID_PASSWORD"
        )

    return password


# ==========================================
# NAME VALIDATION
# ==========================================

def validate_name(full_name):

    if not isinstance(full_name, str):

        raise AuthServiceError(
            "Full name is required",
            "INVALID_NAME"
        )

    full_name = full_name.strip()

    if not 2 <= len(full_name) <= 100:

        raise AuthServiceError(
            "Full name must contain 2 to 100 characters",
            "INVALID_NAME"
        )

    return full_name


# ==========================================
# ROLE VALIDATION
# ==========================================

def validate_role(role):

    if not isinstance(role, str):

        raise AuthServiceError(
            "Account role is required",
            "INVALID_ROLE"
        )

    role = role.strip().lower()

    if role not in Config.ALLOWED_ROLES:

        raise AuthServiceError(
            "Account role must be user or advertiser",
            "INVALID_ROLE"
        )

    return role


# ==========================================
# GET USER PROFILE
# ==========================================

def get_profile(user_id):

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

        raise AuthServiceError(
            "User profile not found",
            "PROFILE_NOT_FOUND",
            404
        )

    return response.data[0]


# ==========================================
# GET ADVERTISER WALLET
# ==========================================

def get_advertiser_wallet(advertiser_id):

    response = (
        get_db()
        .table("wallets")
        .select(
            "advertiser_id, balance, reserved_coins, "
            "total_free_coins, total_purchased_coins, "
            "total_used_coins, updated_at"
        )
        .eq("advertiser_id", str(advertiser_id))
        .limit(1)
        .execute()
    )

    if not response.data:

        raise AuthServiceError(
            "Advertiser wallet is not available",
            "WALLET_NOT_FOUND",
            503
        )

    wallet = response.data[0]

    wallet["available_coins"] = (
        wallet["balance"] - wallet["reserved_coins"]
    )

    wallet["ads_blocked"] = (
        wallet["balance"] <= 0
    )

    wallet["can_serve_ads"] = (
        wallet["available_coins"] >= Config.AD_COST_COINS
    )

    return wallet


# ==========================================
# VERIFY WELCOME CREDITS
# ==========================================

def verify_free_credits(advertiser_id):

    response = (
        get_db()
        .table("wallet_transactions")
        .select("id, coins")
        .eq("advertiser_id", str(advertiser_id))
        .eq("transaction_type", "free_credit")
        .limit(1)
        .execute()
    )

    if not response.data:
        return False

    return (
        response.data[0]["coins"]
        == Config.FREE_AD_COINS
    )


# ==========================================
# SERIALIZE AUTH SESSION
# ==========================================

def serialize_session(session):

    if session is None:
        return None

    return {
        "access_token": session.access_token,
        "refresh_token": session.refresh_token,
        "token_type": session.token_type,
        "expires_in": session.expires_in,
        "expires_at": session.expires_at
    }


# ==========================================
# BUILD AUTHENTICATED USER RESPONSE
# ==========================================

def build_auth_response(user, session):

    if user is None or session is None:

        raise AuthServiceError(
            "Authentication session could not be created",
            "SESSION_NOT_AVAILABLE",
            401
        )

    profile = get_profile(user.id)

    if profile["role"] not in Config.ALLOWED_ROLES:

        raise AuthServiceError(
            "Invalid account role",
            "INVALID_ROLE",
            403
        )

    data = {
        "user": profile,
        "session": serialize_session(session),
        "email_verified": bool(
            getattr(user, "email_confirmed_at", None)
        )
    }

    if profile["role"] == Config.ADVERTISER_ROLE:

        data["wallet"] = get_advertiser_wallet(user.id)

        data["free_credits_granted"] = (
            verify_free_credits(user.id)
        )

    return data


# ==========================================
# REGISTER USER OR ADVERTISER
# ==========================================

@handle_auth_errors
def register_user(
    full_name,
    email,
    password,
    role="user"
):

    full_name = validate_name(full_name)
    email = validate_email(email)
    password = validate_password(password)
    role = validate_role(role)

    auth_client = get_auth_client()

    response = auth_client.auth.sign_up({
        "email": email,
        "password": password,
        "options": {
            "data": {
                "full_name": full_name,
                "role": role
            }
        }
    })

    # If email verification is enabled,
    # Supabase does not return a session yet.

    if response.session is None:

        return {
            "success": True,
            "message": (
                "If registration is available, "
                "check your email for confirmation."
            ),
            "verification_required": True,
            "data": None
        }

    data = build_auth_response(
        response.user,
        response.session
    )

    return {
        "success": True,
        "message": "Registration successful",
        "verification_required": False,
        "data": data
    }


# ==========================================
# REGISTER ADVERTISER
# ==========================================

def register_advertiser(
    full_name,
    email,
    password
):

    return register_user(
        full_name=full_name,
        email=email,
        password=password,
        role=Config.ADVERTISER_ROLE
    )


# ==========================================
# LOGIN
# ==========================================

@handle_auth_errors
def login_user(email, password):

    email = validate_email(email)

    if not isinstance(password, str) or not password:

        raise AuthServiceError(
            "Password is required",
            "INVALID_PASSWORD"
        )

    auth_client = get_auth_client()

    response = auth_client.auth.sign_in_with_password({
        "email": email,
        "password": password
    })

    data = build_auth_response(
        response.user,
        response.session
    )

    return {
        "success": True,
        "message": "Login successful",
        "data": data
    }


# ==========================================
# REFRESH ACCESS TOKEN
# ==========================================

@handle_auth_errors
def refresh_session(refresh_token):

    if (
        not isinstance(refresh_token, str)
        or not refresh_token.strip()
    ):

        raise AuthServiceError(
            "Refresh token is required",
            "MISSING_REFRESH_TOKEN",
            401
        )

    auth_client = get_auth_client()

    response = auth_client.auth.refresh_session(
        refresh_token.strip()
    )

    data = build_auth_response(
        response.user,
        response.session
    )

    return {
        "success": True,
        "message": "Session refreshed successfully",
        "data": data
    }


# ==========================================
# VERIFY EMAIL OTP
# ==========================================

@handle_auth_errors
def verify_email(email, token):

    email = validate_email(email)

    if (
        not isinstance(token, str)
        or not re.fullmatch(r"\d{6,10}", token)
    ):

        raise AuthServiceError(
            "Please enter a valid verification code",
            "INVALID_OTP"
        )

    auth_client = get_auth_client()

    response = auth_client.auth.verify_otp({
        "email": email,
        "token": token,
        "type": "email"
    })

    data = build_auth_response(
        response.user,
        response.session
    )

    return {
        "success": True,
        "message": "Email verified successfully",
        "data": data
    }


# ==========================================
# RESEND EMAIL VERIFICATION
# ==========================================

@handle_auth_errors
def resend_verification(email):

    email = validate_email(email)

    auth_client = get_auth_client()

    auth_client.auth.resend({
        "type": "signup",
        "email": email
    })

    return {
        "success": True,
        "message": (
            "If verification is pending, "
            "check your email."
        )
    }


# ==========================================
# GET COMPLETE ACCOUNT INFORMATION
# ==========================================

@handle_auth_errors
def get_account_details(user_id):

    profile = get_profile(user_id)

    data = {
        "user": profile
    }

    if profile["role"] == Config.ADVERTISER_ROLE:

        data["wallet"] = get_advertiser_wallet(user_id)

        data["free_credits_granted"] = (
            verify_free_credits(user_id)
        )

    return {
        "success": True,
        "data": data
    }


# ==========================================
# UPDATE PROFILE
# ==========================================

@handle_auth_errors
def update_profile(user_id, data):

    if not isinstance(data, dict):

        raise AuthServiceError(
            "Invalid profile data",
            "INVALID_DATA"
        )

    allowed_fields = {
        "full_name",
        "country",
        "state",
        "city",
        "area"
    }

    forbidden_fields = set(data) - allowed_fields

    if forbidden_fields:

        raise AuthServiceError(
            "Unsupported profile fields",
            "INVALID_PROFILE_FIELDS"
        )

    updates = {}

    if "full_name" in data:

        updates["full_name"] = validate_name(
            data["full_name"]
        )

    for field in (
        "country",
        "state",
        "city",
        "area"
    ):

        if field not in data:
            continue

        value = data[field]

        if value is None:

            updates[field] = (
                Config.DEFAULT_COUNTRY
                if field == "country"
                else None
            )

            continue

        if not isinstance(value, str):

            raise AuthServiceError(
                f"Invalid {field}",
                "INVALID_LOCATION"
            )

        value = " ".join(value.split())

        if len(value) > 100:

            raise AuthServiceError(
                f"{field} exceeds maximum length",
                "INVALID_LOCATION"
            )

        if field == "country":

            updates[field] = normalize_country(value or Config.DEFAULT_COUNTRY)

        else:

            updates[field] = value or None

    if not updates:

        raise AuthServiceError(
            "No valid fields provided",
            "EMPTY_UPDATE"
        )

    profile = get_profile(user_id)

    if "city" in updates:
        country = updates.get("country") or profile.get("country") or Config.DEFAULT_COUNTRY
        updates["city"] = normalize_city(updates["city"], normalize_country(country))

    (
        get_db()
        .table("profiles")
        .update(updates)
        .eq("id", str(user_id))
        .execute()
    )

    return {
        "success": True,
        "message": "Profile updated successfully",
        "data": get_profile(user_id)
    }


# ==========================================
# UPDATE USER LOCATION
# ==========================================

def update_location(
    user_id,
    country,
    state=None,
    city=None,
    area=None
):

    return update_profile(
        user_id,
        {
            "country": country,
            "state": state,
            "city": city,
            "area": area
        }
    )


# ==========================================
# LOGOUT
# ==========================================

@handle_auth_errors
def logout_user(access_token):

    if (
        not isinstance(access_token, str)
        or not access_token.strip()
    ):

        raise AuthServiceError(
            "Access token is required",
            "MISSING_TOKEN",
            401
        )

    auth_client = get_auth_client()

    auth_client.auth.admin.sign_out(
        access_token.strip(),
        "local"
    )

    return {
        "success": True,
        "message": "Logged out successfully"
    }
