import logging
from uuid import UUID

from httpx import HTTPError
from postgrest.exceptions import APIError

from database.connection import get_db
from services.storage_service import StorageServiceError, get_advertisement_url


logger = logging.getLogger(__name__)


class AdServiceError(Exception):

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def validate_uuid(value):

    try:
        return str(UUID(str(value)))

    except (ValueError, TypeError):
        raise AdServiceError("Invalid ID")


# ==========================================
# DATABASE ADVERTISEMENT ENGINE
# ==========================================

def execute_ad_action(user_id, action, **kwargs):

    try:
        response = get_db().rpc(
            "process_ad_playback",
            {
                "p_user_id": validate_uuid(user_id),
                "p_action": action,
                **kwargs
            }
        ).execute()
    except (APIError, HTTPError) as error:
        logger.warning("Ad %s failed: %s", action, type(error).__name__)
        raise AdServiceError("Advertisement service unavailable", 503) from None

    result = response.data

    if not isinstance(result, dict):
        raise AdServiceError(
            "Advertisement service unavailable", 503
        )

    if not result.get("success"):

        raise AdServiceError(
            result.get("message", "Advertisement request failed"),
            result.get("status_code", 400)
        )

    return result


# ==========================================
# SELECT LOCATION-BASED ADVERTISEMENT
# ==========================================

def get_next_ad(user_id, session_id):

    result = execute_ad_action(
        user_id,
        "reserve",
        p_session_id=validate_uuid(session_id)
    )

    ad = result.get("data")

    if ad:

        try:
            ad["audio_url"] = get_advertisement_url(ad.pop("audio_path", None))
        except StorageServiceError:
            try:
                cancel_ad(user_id, ad["impression_id"])
            except AdServiceError:
                logger.warning("Could not release reservation after ad audio failed")
            raise

        ad["skip_allowed"] = False

    return result


# ==========================================
# COMPLETE ADVERTISEMENT PLAYBACK
# ==========================================

def get_listener_coin_balance(user_id):
    # Each completed impression is a single, durable reward for its listener.
    try:
        response = (
            get_db().table("ad_impressions").select("id", count="exact", head=True)
            .eq("user_id", validate_uuid(user_id)).eq("status", "completed").execute()
        )
    except (APIError, HTTPError) as error:
        logger.warning("Could not load listener rewards: %s", type(error).__name__)
        raise AdServiceError("Coin balance is temporarily unavailable", 503) from None

    if response.count is None:
        raise AdServiceError("Coin balance is temporarily unavailable", 503)
    return response.count


def get_impression_status(user_id, impression_id):
    try:
        response = (
            get_db().table("ad_impressions").select("status")
            .eq("id", impression_id).eq("user_id", user_id).limit(1).execute()
        )
    except (APIError, HTTPError) as error:
        logger.warning("Could not load impression: %s", type(error).__name__)
        raise AdServiceError("Advertisement service unavailable", 503) from None
    if not response.data:
        raise AdServiceError("Advertisement playback not found", 404)
    return response.data[0]["status"]


def complete_ad(user_id, impression_id, played_seconds):
    user_id = validate_uuid(user_id)
    impression_id = validate_uuid(impression_id)

    try:

        played_seconds = int(played_seconds)

        if not 0 <= played_seconds <= 2_147_483_647:
            raise ValueError

    except (ValueError, TypeError, OverflowError):
        raise AdServiceError("Invalid playback duration")

    status = get_impression_status(user_id, impression_id)
    result = {"success": True, "message": "Advertisement already completed"}
    if status != "completed":
        try:
            result = execute_ad_action(
                user_id, "complete", p_impression_id=impression_id,
                p_played_seconds=played_seconds
            )
        except AdServiceError:
            # The database may have committed while this response was lost or retried.
            if get_impression_status(user_id, impression_id) != "completed":
                raise
        else:
            if get_impression_status(user_id, impression_id) != "completed":
                raise AdServiceError("Advertisement playback was not confirmed", 409)

    data = result.get("data")
    result["data"] = {
        **(data if isinstance(data, dict) else {}),
        "impression_id": impression_id,
        "coins_earned": 1,
        "coin_balance": get_listener_coin_balance(user_id)
    }
    return result


# ==========================================
# CANCEL ADVERTISEMENT PLAYBACK
# ==========================================

def cancel_ad(user_id, impression_id):

    return execute_ad_action(
        user_id,
        "cancel",
        p_impression_id=validate_uuid(impression_id)
    )
