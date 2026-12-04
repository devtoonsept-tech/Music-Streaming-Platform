import logging
from datetime import datetime, timezone

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from config import Config
from database.connection import (
    check_database_connection,
    get_system_health
)

from routes.auth_routes import auth_bp
from routes.music_routes import music_bp
from routes.advertiser_routes import advertiser_bp
from routes.ad_routes import ad_bp
from routes.wallet_routes import wallet_bp


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("httpcore").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


def create_app():

    Config.validate()

    app = Flask(__name__)
    app.config.from_object(Config)
    app.json.sort_keys = False

    CORS(
        app,
        resources={
            r"/api/*": {
                "origins": Config.CORS_ORIGINS,
                "methods": [
                    "GET", "POST", "PUT",
                    "PATCH", "DELETE", "OPTIONS"
                ],
                "allow_headers": [
                    "Content-Type",
                    "Authorization",
                    "Accept",
                    "Cache-Control"
                ]
            }
        },
        supports_credentials=False
    )

    # Register Blueprints

    app.register_blueprint(
        auth_bp, url_prefix="/api/auth"
    )

    app.register_blueprint(
        music_bp, url_prefix="/api/music"
    )

    app.register_blueprint(
        advertiser_bp, url_prefix="/api/advertiser"
    )

    app.register_blueprint(
        ad_bp, url_prefix="/api/ads"
    )

    app.register_blueprint(
        wallet_bp, url_prefix="/api/wallet"
    )

    # Application Routes

    @app.get("/")
    def home():
        return jsonify({
            "success": True,
            "project": Config.APP_NAME,
            "version": Config.APP_VERSION,
            "status": "running",
            "message": "Project Sound API"
        })

    @app.get("/api")
    def api_information():
        return jsonify({
            "success": True,
            "project": Config.APP_NAME,
            "version": Config.APP_VERSION,
            "endpoints": {
                "authentication": "/api/auth",
                "music": "/api/music",
                "advertiser": "/api/advertiser",
                "advertisements": "/api/ads",
                "wallet": "/api/wallet",
                "health": "/api/health",
                "configuration": "/api/config"
            }
        })

    @app.get("/api/health")
    def health():

        connected = check_database_connection()

        return jsonify({
            "success": connected,
            "project": Config.APP_NAME,
            "backend": "running",
            "database": (
                "connected" if connected
                else "disconnected"
            ),
            "status": (
                "healthy" if connected
                else "unhealthy"
            ),
            "timestamp": datetime.now(
                timezone.utc
            ).isoformat()
        }), 200 if connected else 503

    @app.get("/api/health/full")
    def full_health():

        if not Config.DEBUG:
            return jsonify({
                "success": False,
                "message": "Endpoint not available"
            }), 404

        data = get_system_health()
        healthy = data["status"] == "healthy"

        return jsonify({
            "success": healthy,
            "project": Config.APP_NAME,
            "version": Config.APP_VERSION,
            **data
        }), 200 if healthy else 503

    @app.get("/api/config")
    def public_config():

        return jsonify({
            "success": True,
            "data": {
                "application": {
                    "name": Config.APP_NAME,
                    "version": Config.APP_VERSION
                },
                "advertisements": {
                    "free_coins": Config.FREE_AD_COINS,
                    "cost_per_ad": Config.AD_COST_COINS,
                    "songs_per_ad": Config.SONGS_PER_AD,
                    "skip_allowed": Config.AD_SKIP_ALLOWED,
                    "location_targeting":
                        Config.AD_LOCATION_TARGETING
                },
                "wallet": {
                    "auto_block_ads": Config.AUTO_BLOCK_ADS,
                    "payment_enabled": Config.PAYMENT_ENABLED
                },
                "uploads": {
                    "max_request_size_mb":
                        Config.MAX_UPLOAD_SIZE_MB,
                    "audio_formats": sorted(
                        Config.ALLOWED_AUDIO_EXTENSIONS
                    ),
                    "image_formats": sorted(
                        Config.ALLOWED_IMAGE_EXTENSIONS
                    )
                },
                "location": {
                    "default_country": Config.DEFAULT_COUNTRY,
                    "fallback_enabled":
                        Config.LOCATION_FALLBACK_ENABLED
                },
                "roles": sorted(Config.ALLOWED_ROLES)
            }
        })

    # Advertisement Debugging

    @app.after_request
    def process_response(response):

        if (
            request.method == "POST"
            and request.path == "/api/ads/next"
        ):
            result = response.get_json(silent=True) or {}
            ad = result.get("data")

            if isinstance(ad, dict):
                logger.info(
                    "AD SELECTED | Title: %s | Duration: %s",
                    ad.get("title"),
                    ad.get("duration")
                )
            else:
                logger.warning(
                    "AD NOT SELECTED | Status: %s | Reason: %s",
                    response.status_code,
                    result.get("message", "Unknown")
                )

        if (
            request.method == "POST"
            and request.path.startswith("/api/ads/complete/")
            and response.status_code == 200
        ):
            logger.info("ADVERTISEMENT COMPLETION ACCEPTED")

        if (
            request.method == "POST"
            and request.path.startswith("/api/music/complete/")
        ):
            result = response.get_json(silent=True) or {}
            data = result.get("data") or {}

            if isinstance(data, dict) and result.get("success"):
                logger.info(
                    "LISTENED | Count: %s | Ad required: %s",
                    data.get("completed_songs"),
                    data.get("advertisement_required")
                )

        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"

        return response

    # Error Handling

    @app.errorhandler(HTTPException)
    def handle_http_error(error):

        response = error.get_response()

        response.data = app.json.dumps({
            "success": False,
            "error": error.name.upper().replace(" ", "_"),
            "message": (
                error.name if error.code >= 500
                else error.description
            )
        })

        response.content_type = "application/json"

        return response

    @app.errorhandler(Exception)
    def unexpected_error(error):

        logger.exception(
            "BACKEND ERROR | %s %s",
            request.method,
            request.path
        )

        return jsonify({
            "success": False,
            "error": "INTERNAL_SERVER_ERROR",
            "message": "Something went wrong"
        }), 500

    logger.info("All API blueprints registered")

    return app


app = create_app()


if __name__ == "__main__":

    print("=" * 60)
    print("PROJECT SOUND BACKEND")
    print("=" * 60)

    print(
        "Database:",
        "CONNECTED"
        if check_database_connection()
        else "FAILED"
    )

    print("Authentication: READY")
    print("Music APIs: READY")
    print("Advertiser APIs: READY")
    print("Advertisement APIs: READY")
    print("Wallet APIs: READY")

    print("-" * 60)

    print(f"Free Coins: {Config.FREE_AD_COINS}")
    print(f"Songs Per Ad: {Config.SONGS_PER_AD}")
    print(f"Ad Cost: {Config.AD_COST_COINS}")
    print(f"Payment Enabled: {Config.PAYMENT_ENABLED}")
    print("Advertisement Debugging: ENABLED")

    print(f"Server: http://{Config.HOST}:{Config.PORT}")
    print("=" * 60)

    app.run(
        host=Config.HOST,
        port=Config.PORT,
        debug=Config.DEBUG,
        threaded=True,
        use_reloader=False
    )