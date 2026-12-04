from uuid import UUID

from config import Config
from database.connection import get_db


class WalletServiceError(Exception):

    def __init__(self, message, status_code=400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


# ==========================================
# VALIDATE ADVERTISER ID
# ==========================================

def validate_uuid(value):

    try:
        return str(UUID(str(value)))

    except (ValueError, TypeError):
        raise WalletServiceError("Invalid advertiser ID")


# ==========================================
# GET WALLET RECORD
# ==========================================

def get_wallet_record(advertiser_id):

    advertiser_id = validate_uuid(advertiser_id)

    response = (
        get_db()
        .table("wallets")
        .select("*")
        .eq("advertiser_id", advertiser_id)
        .limit(1)
        .execute()
    )

    if not response.data:
        raise WalletServiceError("Wallet not found", 404)

    return response.data[0]


# ==========================================
# GET WALLET BALANCE
# ==========================================

def get_wallet_balance(advertiser_id):

    wallet = get_wallet_record(advertiser_id)

    balance = wallet["balance"]
    reserved = wallet["reserved_coins"]
    available = balance - reserved

    return {
        "success": True,
        "data": {
            "advertiser_id": wallet["advertiser_id"],
            "balance": balance,
            "reserved_coins": reserved,
            "available_coins": available,
            "free_coins": wallet["total_free_coins"],
            "purchased_coins": wallet["total_purchased_coins"],
            "used_coins": wallet["total_used_coins"],
            "remaining_ad_plays": available // Config.AD_COST_COINS,
            "ads_blocked": balance <= 0,
            "can_serve_ads": available >= Config.AD_COST_COINS,
            "cost_per_ad": Config.AD_COST_COINS,
            "payment_enabled": Config.PAYMENT_ENABLED,
            "updated_at": wallet["updated_at"]
        }
    }


# ==========================================
# GET TRANSACTION HISTORY
# ==========================================

def get_wallet_transactions(
    advertiser_id,
    page=1,
    limit=20
):

    advertiser_id = validate_uuid(advertiser_id)

    get_wallet_record(advertiser_id)

    page = max(1, int(page))
    limit = min(100, max(1, int(limit)))

    start = (page - 1) * limit
    end = start + limit - 1

    response = (
        get_db()
        .table("wallet_transactions")
        .select("*", count="exact")
        .eq("advertiser_id", advertiser_id)
        .order("created_at", desc=True)
        .range(start, end)
        .execute()
    )

    total = response.count or 0

    return {
        "success": True,
        "data": response.data,
        "pagination": {
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit
        }
    }


# ==========================================
# GET WALLET STATISTICS
# ==========================================

def get_wallet_statistics(advertiser_id):

    advertiser_id = validate_uuid(advertiser_id)

    wallet = get_wallet_record(advertiser_id)

    balance = wallet["balance"]
    used = wallet["total_used_coins"]

    total_credits = (
        wallet["total_free_coins"]
        + wallet["total_purchased_coins"]
    )

    usage_percentage = (
        round((used / total_credits) * 100, 2)
        if total_credits > 0 else 0
    )

    response = (
        get_db()
        .table("ad_impressions")
        .select("id", count="exact")
        .eq("advertiser_id", advertiser_id)
        .eq("status", "completed")
        .limit(1)
        .execute()
    )

    return {
        "success": True,
        "data": {
            "total_credits": total_credits,
            "used_coins": used,
            "remaining_coins": balance,
            "reserved_coins": wallet["reserved_coins"],
            "total_ad_plays": response.count or 0,
            "usage_percentage": usage_percentage,
            "wallet_status": (
                "blocked" if balance <= 0 else "active"
            )
        }
    }


# ==========================================
# CHECK ADVERTISEMENT ELIGIBILITY
# ==========================================

def check_ad_eligibility(advertiser_id):

    wallet = get_wallet_record(advertiser_id)

    available = (
        wallet["balance"] - wallet["reserved_coins"]
    )

    eligible = available >= Config.AD_COST_COINS

    return {
        "success": True,
        "data": {
            "eligible": eligible,
            "available_coins": available,
            "required_coins": Config.AD_COST_COINS,
            "message": (
                "Advertisements can run"
                if eligible
                else "No available coins. Advertisements unavailable."
            )
        }
    }


# ==========================================
# GET COMPLETE WALLET DASHBOARD
# ==========================================

def get_wallet_dashboard(advertiser_id):

    return {
        "success": True,
        "data": {
            "wallet": get_wallet_balance(
                advertiser_id
            )["data"],

            "statistics": get_wallet_statistics(
                advertiser_id
            )["data"],

            "recent_transactions": get_wallet_transactions(
                advertiser_id,
                page=1,
                limit=10
            )["data"]
        }
    }


# ==========================================
# RECHARGE - DISABLED FOR MVP
# ==========================================

def recharge_wallet(advertiser_id):

    get_wallet_record(advertiser_id)

    raise WalletServiceError(
        "Wallet recharge is currently unavailable",
        403
    )