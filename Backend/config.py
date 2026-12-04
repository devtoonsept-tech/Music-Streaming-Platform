
import os
from pathlib import Path
from dotenv import load_dotenv


# ==========================================
# LOAD ENVIRONMENT VARIABLES
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def get_bool(key, default=False):
    value = os.getenv(key, str(default))
    return value.strip().lower() in ("true", "1", "yes", "on")


def get_int(key, default):
    return int(os.getenv(key, str(default)))


# ==========================================
# APPLICATION CONFIGURATION
# ==========================================

class Config:

    BASE_DIR = BASE_DIR

    APP_NAME = os.getenv("APP_NAME", "Project Sound")
    APP_VERSION = "1.0.0"

    DEBUG = get_bool("FLASK_DEBUG", False)
    PORT = get_int("PORT", 5000)

    HOST = "127.0.0.1"

    # ==========================================
    # SUPABASE CONFIGURATION
    # ==========================================

    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_PUBLISHABLE_KEY = os.getenv(
        "SUPABASE_PUBLISHABLE_KEY", ""
    )
    SUPABASE_SECRET_KEY = os.getenv(
        "SUPABASE_SECRET_KEY", ""
    )

    # ==========================================
    # STORAGE CONFIGURATION
    # ==========================================

    MUSIC_BUCKET = os.getenv(
        "MUSIC_BUCKET", "music"
    )

    ADVERTISEMENT_BUCKET = os.getenv(
        "ADVERTISEMENT_BUCKET", "advertisements"
    )

    COVER_BUCKET = os.getenv(
        "COVER_BUCKET", "covers"
    )

    MAX_UPLOAD_SIZE_MB = get_int(
        "MAX_UPLOAD_SIZE_MB", 50
    )

    MAX_CONTENT_LENGTH = MAX_UPLOAD_SIZE_MB * 1024 * 1024

    SIGNED_URL_EXPIRY = 3600

    ALLOWED_AUDIO_EXTENSIONS = {
        "mp3",
        "wav",
        "ogg",
        "m4a",
        "aac",
        "flac"
    }

    ALLOWED_IMAGE_EXTENSIONS = {
        "jpg",
        "jpeg",
        "png",
        "webp"
    }

    # ==========================================
    # ADVERTISEMENT CONFIGURATION
    # ==========================================

    FREE_AD_COINS = get_int(
        "FREE_AD_COINS", 50
    )

    AD_COST_COINS = get_int(
        "AD_COST_COINS", 1
    )

    SONGS_PER_AD = get_int(
        "SONGS_PER_AD", 2
    )

    AD_RESERVATION_TIMEOUT_MINUTES = get_int(
        "AD_RESERVATION_TIMEOUT_MINUTES", 10
    )

    AD_LOCATION_TARGETING = get_bool(
        "AD_LOCATION_TARGETING", True
    )

    AD_SKIP_ALLOWED = get_bool(
        "AD_SKIP_ALLOWED", False
    )

    # ==========================================
    # WALLET CONFIGURATION
    # ==========================================

    AUTO_BLOCK_ADS = get_bool(
        "AUTO_BLOCK_ADS", True
    )

    PAYMENT_ENABLED = get_bool(
        "PAYMENT_ENABLED", False
    )

    # ==========================================
    # LOCATION CONFIGURATION
    # ==========================================

    DEFAULT_COUNTRY = os.getenv(
        "DEFAULT_COUNTRY", "India"
    )

    LOCATION_FALLBACK_ENABLED = get_bool(
        "LOCATION_FALLBACK_ENABLED", True
    )

    # ==========================================
    # FRONTEND CONFIGURATION
    # ==========================================

    FRONTEND_URL = os.getenv(
        "FRONTEND_URL",
        "http://127.0.0.1:5500"
    )

    BACKEND_URL = os.getenv(
        "BACKEND_URL",
        "http://127.0.0.1:5000"
    )

    CORS_ORIGINS = list(dict.fromkeys([
        FRONTEND_URL,
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:3000",
        "http://localhost:3000"
    ]))

    # ==========================================
    # USER ROLES
    # ==========================================

    USER_ROLE = "user"
    ADVERTISER_ROLE = "advertiser"

    ALLOWED_ROLES = {
        USER_ROLE,
        ADVERTISER_ROLE
    }

    # ==========================================
    # CONFIGURATION VALIDATION
    # ==========================================

    @classmethod
    def validate(cls):

        required_variables = {
            "SUPABASE_URL": cls.SUPABASE_URL,
            "SUPABASE_PUBLISHABLE_KEY":
                cls.SUPABASE_PUBLISHABLE_KEY,
            "SUPABASE_SECRET_KEY":
                cls.SUPABASE_SECRET_KEY
        }

        missing_variables = [
            key
            for key, value in required_variables.items()
            if not value or not value.strip()
        ]

        if missing_variables:
            raise RuntimeError(
                "Missing environment variables: "
                + ", ".join(missing_variables)
            )

        if not cls.SUPABASE_URL.startswith("https://"):
            raise ValueError("Invalid Supabase URL")

        if not cls.SUPABASE_PUBLISHABLE_KEY.startswith(
            "sb_publishable_"
        ):
            raise ValueError("Invalid Supabase publishable key format")

        if not cls.SUPABASE_SECRET_KEY.startswith(
            "sb_secret_"
        ):
            raise ValueError("Invalid Supabase secret key format")

        if cls.FREE_AD_COINS != 50:
            raise ValueError(
                "Free advertiser coins must be 50"
            )

        if cls.AD_COST_COINS != 1:
            raise ValueError(
                "Advertisement cost must be 1 coin"
            )

        if cls.SONGS_PER_AD != 2:
            raise ValueError(
                "Advertisements must play after 2 songs"
            )

        if cls.MAX_UPLOAD_SIZE_MB <= 0:
            raise ValueError(
                "Upload size must be greater than zero"
            )

        if cls.AD_RESERVATION_TIMEOUT_MINUTES <= 0:
            raise ValueError(
                "Reservation timeout must be greater than zero"
            )

        if not 1 <= cls.PORT <= 65535:
            raise ValueError("Invalid server port")

        if cls.PAYMENT_ENABLED:
            raise ValueError(
                "Payment integration is not available in this MVP"
            )

        return True


# ==========================================
# TEST CONFIGURATION
# ==========================================

if __name__ == "__main__":

    Config.validate()

    print("=" * 55)
    print("PROJECT SOUND - CONFIGURATION")
    print("=" * 55)

    print(f"Application       : {Config.APP_NAME}")
    print(f"Version           : {Config.APP_VERSION}")
    print(f"Debug Mode        : {Config.DEBUG}")
    print(f"Server Port       : {Config.PORT}")

    print("-" * 55)

    print("Supabase URL      : Configured")
    print("Publishable Key   : Configured")
    print("Secret Key        : Configured")

    print("-" * 55)

    print(f"Music Bucket      : {Config.MUSIC_BUCKET}")
    print(f"Ads Bucket        : {Config.ADVERTISEMENT_BUCKET}")
    print(f"Cover Bucket      : {Config.COVER_BUCKET}")
    print(f"Max Request Size  : {Config.MAX_UPLOAD_SIZE_MB} MB")

    print("-" * 55)

    print(f"Free Ad Coins     : {Config.FREE_AD_COINS}")
    print(f"Cost Per Ad       : {Config.AD_COST_COINS} Coin")
    print(f"Songs Per Ad      : {Config.SONGS_PER_AD}")
    print(f"Location Targeting: {Config.AD_LOCATION_TARGETING}")
    print(f"Ad Skip Allowed   : {Config.AD_SKIP_ALLOWED}")
    print(f"Auto Block Ads    : {Config.AUTO_BLOCK_ADS}")
    print(f"Payment Enabled   : {Config.PAYMENT_ENABLED}")

    print("=" * 55)
    print("CONFIGURATION LOADED SUCCESSFULLY")
    print("=" * 55)