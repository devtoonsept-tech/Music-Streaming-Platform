
import logging

from supabase import create_client, Client
from supabase.client import ClientOptions
from config import Config


# ==========================================
# CONFIGURATION VALIDATION
# ==========================================

Config.validate()

logger = logging.getLogger(__name__)


# ==========================================
# SUPABASE ADMIN CLIENT
# ==========================================

def create_admin_client() -> Client:

    return create_client(
        Config.SUPABASE_URL,
        Config.SUPABASE_SECRET_KEY,
        options=ClientOptions(
            schema="public",
            auto_refresh_token=False,
            persist_session=False,
            postgrest_client_timeout=15,
            storage_client_timeout=60
        )
    )


supabase: Client = create_admin_client()


# ==========================================
# DATABASE CLIENT
# ==========================================

def get_db() -> Client:

    return supabase


# ==========================================
# AUTHENTICATION CLIENT
# ==========================================

def get_auth_client() -> Client:

    return create_client(
        Config.SUPABASE_URL,
        Config.SUPABASE_PUBLISHABLE_KEY,
        options=ClientOptions(
            auto_refresh_token=False,
            persist_session=False,
            postgrest_client_timeout=15
        )
    )


# ==========================================
# STORAGE CLIENT
# ==========================================

def get_storage():

    return supabase.storage


def get_music_storage():

    return supabase.storage.from_(
        Config.MUSIC_BUCKET
    )


def get_advertisement_storage():

    return supabase.storage.from_(
        Config.ADVERTISEMENT_BUCKET
    )


def get_cover_storage():

    return supabase.storage.from_(
        Config.COVER_BUCKET
    )


# ==========================================
# DATABASE CONNECTION CHECK
# ==========================================

def check_database_connection() -> bool:

    try:

        supabase.table("profiles") \
            .select("id") \
            .limit(1) \
            .execute()

        return True

    except Exception as error:

        logger.error(
            "Database connection failed: %s",
            type(error).__name__
        )

        return False


# ==========================================
# REQUIRED DATABASE TABLES
# ==========================================

REQUIRED_TABLES = [
    "profiles",
    "songs",
    "advertisements",
    "ad_locations",
    "wallets",
    "wallet_transactions",
    "ad_impressions",
    "payments",
    "listening_history"
]


# ==========================================
# VERIFY DATABASE TABLES
# ==========================================

def check_database_tables() -> dict:

    results = {}

    for table_name in REQUIRED_TABLES:

        try:

            supabase.table(table_name) \
                .select("*") \
                .limit(0) \
                .execute()

            results[table_name] = True

        except Exception as error:

            results[table_name] = False

            logger.error(
                "Table check failed for %s: %s",
                table_name,
                type(error).__name__
            )

    return results


# ==========================================
# VERIFY STORAGE BUCKETS
# ==========================================

def check_storage_connection() -> dict:

    required_buckets = [
        Config.MUSIC_BUCKET,
        Config.ADVERTISEMENT_BUCKET,
        Config.COVER_BUCKET
    ]

    results = {}

    try:

        buckets = supabase.storage.list_buckets()

        available_buckets = {
            bucket.name: bucket
            for bucket in buckets
        }

        for bucket_name in required_buckets:

            bucket = available_buckets.get(bucket_name)

            results[bucket_name] = (
                bucket is not None
                and not bucket.public
            )

    except Exception as error:

        logger.error(
            "Storage connection failed: %s",
            type(error).__name__
        )

        results = {
            bucket_name: False
            for bucket_name in required_buckets
        }

    return results


# ==========================================
# COMPLETE SYSTEM HEALTH CHECK
# ==========================================

def get_system_health() -> dict:

    database_connected = check_database_connection()

    tables = check_database_tables()
    storage = check_storage_connection()

    tables_ready = all(tables.values())
    storage_ready = all(storage.values())

    healthy = (
        database_connected
        and tables_ready
        and storage_ready
    )

    return {
        "database": database_connected,
        "tables": tables,
        "storage": storage,
        "tables_ready": tables_ready,
        "storage_ready": storage_ready,
        "status": "healthy" if healthy else "unhealthy"
    }


# ==========================================
# SIGNED STORAGE URL
# ==========================================

def generate_signed_url(
    bucket_name: str,
    file_path: str,
    expiry: int = Config.SIGNED_URL_EXPIRY
) -> str:

    allowed_buckets = {
        Config.MUSIC_BUCKET,
        Config.ADVERTISEMENT_BUCKET,
        Config.COVER_BUCKET
    }

    if bucket_name not in allowed_buckets:

        raise ValueError("Invalid storage bucket")

    if not file_path or not file_path.strip():

        raise ValueError("File path is required")

    if not 1 <= expiry <= 3600:

        raise ValueError("Invalid signed URL expiry")

    response = supabase.storage.from_(
        bucket_name
    ).create_signed_url(
        file_path,
        expiry
    )

    signed_url = response.get("signedURL")

    if not signed_url:

        raise RuntimeError(
            "Failed to generate signed URL"
        )

    return signed_url


# ==========================================
# TEST DATABASE AND STORAGE CONNECTION
# ==========================================

if __name__ == "__main__":

    logging.basicConfig(
        level=logging.WARNING,
        format="%(levelname)s: %(message)s"
    )

    print("=" * 60)
    print("PROJECT SOUND - SUPABASE CONNECTION TEST")
    print("=" * 60)

    health = get_system_health()

    print("\nDATABASE CONNECTION")
    print("-" * 60)

    print(
        "Supabase Database :",
        "CONNECTED"
        if health["database"]
        else "FAILED"
    )

    print("\nDATABASE TABLES")
    print("-" * 60)

    for table_name, status in health["tables"].items():

        print(
            f"{table_name:<25} : "
            f"{'READY' if status else 'FAILED'}"
        )

    print("\nSTORAGE BUCKETS")
    print("-" * 60)

    for bucket_name, status in health["storage"].items():

        print(
            f"{bucket_name:<25} : "
            f"{'READY (PRIVATE)' if status else 'FAILED OR PUBLIC'}"
        )

    print("\nSYSTEM STATUS")
    print("-" * 60)

    if health["status"] == "healthy":

        print("ALL SYSTEMS OPERATIONAL")

    else:

        print("SYSTEM CONFIGURATION INCOMPLETE")

    print("=" * 60)

    raise SystemExit(
        0 if health["status"] == "healthy" else 1
    )