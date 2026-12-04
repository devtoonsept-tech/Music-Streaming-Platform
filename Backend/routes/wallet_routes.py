from flask import Blueprint, request, jsonify

from middleware.auth_middleware import (
    require_advertiser,
    get_current_user_id
)

from services.wallet_service import (
    WalletServiceError,
    get_wallet_balance,
    get_wallet_transactions,
    get_wallet_statistics,
    check_ad_eligibility,
    get_wallet_dashboard,
    recharge_wallet
)


wallet_bp = Blueprint("wallet", __name__)


# ==========================================
# ERROR HANDLING
# ==========================================

@wallet_bp.errorhandler(WalletServiceError)
def handle_wallet_error(error):

    return jsonify({
        "success": False,
        "message": error.message
    }), error.status_code


# ==========================================
# GET WALLET BALANCE
# ==========================================

@wallet_bp.get("/balance")
@require_advertiser
def balance():

    result = get_wallet_balance(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# GET WALLET TRANSACTIONS
# ==========================================

@wallet_bp.get("/transactions")
@require_advertiser
def transactions():

    page = request.args.get("page", 1, type=int)
    limit = request.args.get("limit", 20, type=int)

    result = get_wallet_transactions(
        advertiser_id=get_current_user_id(),
        page=page,
        limit=limit
    )

    return jsonify(result), 200


# ==========================================
# GET WALLET STATISTICS
# ==========================================

@wallet_bp.get("/statistics")
@require_advertiser
def statistics():

    result = get_wallet_statistics(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# CHECK ADVERTISEMENT ELIGIBILITY
# ==========================================

@wallet_bp.get("/eligibility")
@require_advertiser
def eligibility():

    result = check_ad_eligibility(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# WALLET DASHBOARD
# ==========================================

@wallet_bp.get("/dashboard")
@require_advertiser
def dashboard():

    result = get_wallet_dashboard(
        get_current_user_id()
    )

    return jsonify(result), 200


# ==========================================
# WALLET RECHARGE - DISABLED
# ==========================================

@wallet_bp.post("/recharge")
@require_advertiser
def recharge():

    result = recharge_wallet(
        get_current_user_id()
    )

    return jsonify(result), 200