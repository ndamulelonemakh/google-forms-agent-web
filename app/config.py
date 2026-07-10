import base64
from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from loguru import logger

from app.database import FirestoreCRUD


class AppConfig(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    FLASK_ENV: str = "production"
    AUTH_SECRET: str = ""
    # Download from: https://console.developers.google.com/apis/credentials
    GOOGLE_CREDENTIALS_FILE: str = ""
    AUTH_CALLBACK_URL: str = "https://localhost:5000/callback"

    DEFAULT_UPLOAD_FOLDER_ID: str = ""

    MCP_SERVER_URL: str = ""
    MCP_AUTH_SECRET: str = ""
    MCP_AUTH_CLIENT_ID: str = "google-forms-agent"
    MCP_AUTH_TOKEN_TTL_SECONDS: int = Field(default=3600, ge=60)

    FIRESTORE_DATABASE_NAME: str = "(default)"
    FIRESTORE_COLLECTION: str = "google-form-agent-forms"
    FIREBASE_CREDENTIALS_PATH: str = ""

    # Optional base64/JSON string values of credentials (convenient for platforms like Fly.io or Railway)
    GOOGLE_CREDENTIALS_JSON_BASE64: str = ""
    FIREBASE_CREDENTIALS_JSON_BASE64: str = ""

    APP_NAME: str = "Google Forms Agent"
    DESC: str = "A Flask web application that demonstrates how to use Google's [Gemini Models]() and [Pydantic AI]() to quickly create Google Forms from Natural Language Instructions"


def _ensure_credentials_file(value_str: str, target_path_str: str, file_label: str) -> str:
    """Decodes base64 or parses raw JSON and writes it to target_path if it doesn't exist."""
    if not value_str:
        return target_path_str
    
    target_path = Path(target_path_str)
    if not target_path.exists():
        try:
            logger.info(f"Decoding and writing {file_label} from environment variable...")
            target_path.parent.mkdir(parents=True, exist_ok=True)
            
            try:
                import json
                cleaned_str = value_str.strip()
                json.loads(cleaned_str)
                decoded_bytes = cleaned_str.encode("utf-8")
            except Exception:
                decoded_bytes = base64.b64decode(value_str.strip())
                
            with open(target_path, "wb") as f:
                f.write(decoded_bytes)
            logger.info(f"Successfully wrote {file_label} to {target_path}")
        except Exception as e:
            logger.error(f"Failed to write {file_label} from environment variable: {e}")
    return str(target_path)


settings = AppConfig()

if settings.GOOGLE_CREDENTIALS_JSON_BASE64:
    if not settings.GOOGLE_CREDENTIALS_FILE:
        settings.GOOGLE_CREDENTIALS_FILE = ".google/credentials.json"
    settings.GOOGLE_CREDENTIALS_FILE = _ensure_credentials_file(
        settings.GOOGLE_CREDENTIALS_JSON_BASE64,
        settings.GOOGLE_CREDENTIALS_FILE,
        "Google Credentials"
    )

if settings.FIREBASE_CREDENTIALS_JSON_BASE64:
    if not settings.FIREBASE_CREDENTIALS_PATH:
        settings.FIREBASE_CREDENTIALS_PATH = ".google/firebase_credentials.json"
    settings.FIREBASE_CREDENTIALS_PATH = _ensure_credentials_file(
        settings.FIREBASE_CREDENTIALS_JSON_BASE64,
        settings.FIREBASE_CREDENTIALS_PATH,
        "Firebase Credentials"
    )

if not settings.MCP_SERVER_URL:
    logger.warning("MCP_SERVER_URL is not set. Configure it in your environment to enable form generation.")

if not settings.AUTH_SECRET:
    logger.warning("AUTH_SECRET is not set. Configure it in your environment before running the app.")

db_client = None

try:
    firebase_credentials_path = Path(settings.FIREBASE_CREDENTIALS_PATH)
    if settings.FIREBASE_CREDENTIALS_PATH and firebase_credentials_path.exists():
        db_client = FirestoreCRUD(
            credentials_path=str(firebase_credentials_path),
            project_id=None,
            database_name=settings.FIRESTORE_DATABASE_NAME,
        )
        if not db_client.db:
            logger.warning(
                "Firestore client could not be initialized. Persistence is disabled."
            )
            db_client = None
    else:
        logger.info("Firebase credentials not configured. Firestore persistence is disabled.")
except Exception as e:
    logger.warning(f"Failed to initialize Firestore client. Persistence is disabled: {e}")
    db_client = None
