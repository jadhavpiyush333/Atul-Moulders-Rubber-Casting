import json
from pathlib import Path
from threading import Lock
from typing import Any

from app.core.config import get_settings


_firebase_app: Any | None = None
_initialization_lock = Lock()


class FirebaseConfigurationError(RuntimeError):
    pass


def _credential_path() -> Path:
    settings = get_settings()
    configured = (
        settings.GOOGLE_APPLICATION_CREDENTIALS.strip()
        or settings.FIREBASE_ADMIN_CREDENTIALS_PATH.strip()
    )
    if not configured:
        raise FirebaseConfigurationError("Firebase Admin credentials are not configured.")
    return Path(configured).expanduser()


def initialize_firebase_admin() -> Any:
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    with _initialization_lock:
        if _firebase_app is not None:
            return _firebase_app

        try:
            import firebase_admin
            from firebase_admin import credentials
        except ImportError as exc:
            raise FirebaseConfigurationError("Firebase Admin SDK is not installed.") from exc

        try:
            existing = firebase_admin.get_app()
            _firebase_app = existing
            return existing
        except ValueError:
            pass

        path = _credential_path()
        if not path.is_file():
            raise FirebaseConfigurationError("Firebase Admin credential file was not found.")

        try:
            with path.open("r", encoding="utf-8") as credential_file:
                document = json.load(credential_file)
        except (OSError, json.JSONDecodeError) as exc:
            raise FirebaseConfigurationError("Firebase Admin credential file is invalid.") from exc

        if not isinstance(document, dict):
            raise FirebaseConfigurationError("Firebase Admin credential file is invalid.")
        if document.get("type") != "service_account":
            raise FirebaseConfigurationError("Firebase Admin credential file is invalid.")

        settings = get_settings()
        project_id = settings.FIREBASE_PROJECT_ID.strip()
        if not project_id:
            raise FirebaseConfigurationError("Firebase project identity is not configured.")
        if document.get("project_id") != project_id:
            raise FirebaseConfigurationError("Firebase credential project identity does not match.")
        if not document.get("private_key") or not document.get("client_email"):
            raise FirebaseConfigurationError("Firebase Admin credential file is incomplete.")

        try:
            credential = credentials.Certificate(str(path))
            _firebase_app = firebase_admin.initialize_app(
                credential,
                {"projectId": project_id},
            )
        except Exception as exc:
            raise FirebaseConfigurationError("Firebase Admin initialization failed.") from exc

        return _firebase_app
