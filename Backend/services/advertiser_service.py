from uuid import UUID, uuid4

from config import Config
from database.connection import get_db

from services.storage_service import (
    upload_advertisement,
    get_advertisement_url,
    delete_advertisement
)

from services.auth_service import get_advertiser_wallet
from services.location_service import normalize_city, normalize_country


class AdvertiserServiceError(Exception):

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

    except (ValueError, TypeError):
        raise AdvertiserServiceError("Invalid ID")


def validate_text(value, field, required=False):

    if value is None:
        value = ""

    if not isinstance(value, str):
        raise AdvertiserServiceError(f"Invalid {field}")

    value = value.strip()

    if required and not value:
        raise AdvertiserServiceError(f"{field} is required")

    if len(value) > 500:
        raise AdvertiserServiceError(f"{field} is too long")

    return value or None


# ==========================================
# ADVERTISEMENT RECORD
# ==========================================

def get_advertisement_record(advertiser_id, ad_id):

    advertiser_id = validate_uuid(advertiser_id)
    ad_id = validate_uuid(ad_id)

    response = (
        get_db()
        .table("advertisements")
        .select("*")
        .eq("id", ad_id)
        .eq("advertiser_id", advertiser_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise AdvertiserServiceError(
            "Advertisement not found", 404
        )

    return response.data[0]


# ==========================================
# SERIALIZE ADVERTISEMENT
# ==========================================

def serialize_advertisement(ad, include_audio=False):

    data = dict(ad)

    audio_path = data.pop("audio_path", None)

    locations = (
        get_db()
        .table("ad_locations")
        .select("*")
        .eq("ad_id", ad["id"])
        .execute()
    )

    data["locations"] = locations.data

    if include_audio and audio_path:
        data["audio_url"] = get_advertisement_url(audio_path)

    return data


# ==========================================
# CREATE ADVERTISEMENT
# ==========================================

def create_advertisement(advertiser_id, audio_file, data):

    advertiser_id = validate_uuid(advertiser_id)

    title = validate_text(
        data.get("title"), "Title", True
    )

    description = validate_text(
        data.get("description"), "Description"
    )

    try:
        duration = int(data.get("duration", 0))

        if not 1 <= duration <= 120:
            raise ValueError

    except (TypeError, ValueError, OverflowError):
        raise AdvertiserServiceError(
            "Advertisement duration must be 1 to 120 seconds"
        )

    country = normalize_country(validate_text(
        data.get("country") or Config.DEFAULT_COUNTRY, "Country", True
    ))
    location = {
        "country": country,
        "state": validate_text(data.get("state"), "State"),
        "city": normalize_city(validate_text(data.get("city"), "City"), country),
        "area": validate_text(data.get("area"), "Area"),
        "pincode": validate_text(
            data.get("pincode"), "Pincode"
        )
    }

    wallet = get_advertiser_wallet(advertiser_id)

    ad_id = str(uuid4())

    audio = upload_advertisement(
        audio_file,
        advertiser_id
    )

    audio_path = audio["file_path"]

    ad_data = {
        "id": ad_id,
        "advertiser_id": advertiser_id,
        "title": title,
        "description": description,
        "audio_path": audio_path,
        "duration": duration,
        "status": "paused",
        "total_impressions": 0
    }

    db = get_db()

    try:

        db.table("advertisements").insert(
            ad_data
        ).execute()

        db.table("ad_locations").insert({
            "ad_id": ad_id,
            **location
        }).execute()

        if wallet["balance"] <= 0:
            status = "blocked"
        else:
            status = "active"

        response = (
            db.table("advertisements")
            .update({"status": status})
            .eq("id", ad_id)
            .eq("advertiser_id", advertiser_id)
            .execute()
        )

        if not response.data:
            raise AdvertiserServiceError(
                "Advertisement creation failed", 500
            )

    except Exception:

        try:
            db.table("advertisements").delete().eq(
                "id", ad_id
            ).eq(
                "advertiser_id", advertiser_id
            ).execute()

            delete_advertisement(
                audio_path, advertiser_id
            )

        except Exception:
            pass

        raise

    return {
        "success": True,
        "message": "Advertisement created successfully",
        "data": serialize_advertisement(response.data[0])
    }


# ==========================================
# GET ADVERTISER'S ADVERTISEMENTS
# ==========================================

def get_advertisements(advertiser_id):

    advertiser_id = validate_uuid(advertiser_id)

    response = (
        get_db()
        .table("advertisements")
        .select("*")
        .eq("advertiser_id", advertiser_id)
        .order("created_at", desc=True)
        .execute()
    )

    return {
        "success": True,
        "data": [
            serialize_advertisement(ad)
            for ad in response.data
        ]
    }


# ==========================================
# GET SINGLE ADVERTISEMENT
# ==========================================

def get_advertisement(advertiser_id, ad_id):

    ad = get_advertisement_record(
        advertiser_id, ad_id
    )

    return {
        "success": True,
        "data": serialize_advertisement(
            ad, include_audio=True
        )
    }


# ==========================================
# UPDATE ADVERTISEMENT DETAILS
# ==========================================

def update_advertisement(advertiser_id, ad_id, data):

    get_advertisement_record(advertiser_id, ad_id)

    updates = {}

    for field in ("title", "description"):

        if field in data:

            updates[field] = validate_text(
                data[field],
                field,
                required=(field == "title")
            )

    if not updates:
        raise AdvertiserServiceError(
            "No valid fields provided"
        )

    response = (
        get_db()
        .table("advertisements")
        .update(updates)
        .eq("id", ad_id)
        .eq("advertiser_id", advertiser_id)
        .execute()
    )

    if not response.data:
        raise AdvertiserServiceError(
            "Advertisement not found", 404
        )

    return {
        "success": True,
        "message": "Advertisement updated successfully",
        "data": serialize_advertisement(response.data[0])
    }


# ==========================================
# PAUSE OR ACTIVATE ADVERTISEMENT
# ==========================================

def update_ad_status(advertiser_id, ad_id, status):

    get_advertisement_record(advertiser_id, ad_id)

    if status not in ("active", "paused"):
        raise AdvertiserServiceError("Invalid status")

    wallet = get_advertiser_wallet(advertiser_id)

    if status == "active" and wallet["balance"] <= 0:

        raise AdvertiserServiceError(
            "Insufficient coins. Advertisement is blocked",
            403
        )

    response = (
        get_db()
        .table("advertisements")
        .update({"status": status})
        .eq("id", ad_id)
        .eq("advertiser_id", advertiser_id)
        .execute()
    )

    if not response.data:
        raise AdvertiserServiceError(
            "Advertisement not found", 404
        )

    return {
        "success": True,
        "message": "Advertisement status updated",
        "data": serialize_advertisement(response.data[0])
    }


# ==========================================
# ADVERTISER DASHBOARD
# ==========================================

def get_dashboard(advertiser_id):

    advertiser_id = validate_uuid(advertiser_id)

    wallet = get_advertiser_wallet(advertiser_id)

    response = (
        get_db()
        .table("advertisements")
        .select("id, status, total_impressions")
        .eq("advertiser_id", advertiser_id)
        .execute()
    )

    ads = response.data

    return {
        "success": True,
        "data": {
            "wallet": wallet,

            "statistics": {
                "total_ads": len(ads),

                "active_ads": sum(
                    ad["status"] == "active"
                    and wallet["balance"] > 0
                    for ad in ads
                ),

                "paused_ads": sum(
                    ad["status"] == "paused"
                    for ad in ads
                ),

                "blocked_ads": sum(
                    ad["status"] == "blocked"
                    or (
                        ad["status"] == "active"
                        and wallet["balance"] <= 0
                    )
                    for ad in ads
                ),

                "total_impressions": sum(
                    ad["total_impressions"]
                    for ad in ads
                ),

                "available_coins": wallet["available_coins"],

                "used_coins": wallet["total_used_coins"],

                "free_coins": Config.FREE_AD_COINS,

                "payment_enabled": False
            }
        }
    }


# ==========================================
# GET ADVERTISEMENT STATISTICS
# ==========================================

def get_ad_statistics(advertiser_id, ad_id):

    ad = get_advertisement_record(
        advertiser_id, ad_id
    )

    response = (
        get_db()
        .table("ad_impressions")
        .select("id", count="exact")
        .eq("ad_id", ad_id)
        .eq("advertiser_id", advertiser_id)
        .eq("status", "completed")
        .limit(1)
        .execute()
    )

    impressions = response.count or 0

    return {
        "success": True,
        "data": {
            "ad_id": ad_id,
            "title": ad["title"],
            "status": ad["status"],
            "total_impressions": impressions,
            "coins_used": impressions * Config.AD_COST_COINS
        }
    }
