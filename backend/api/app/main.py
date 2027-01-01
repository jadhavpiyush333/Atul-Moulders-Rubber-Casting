from fastapi import FastAPI

from app.core.config import get_settings
from app.core.firebase_admin import FirebaseConfigurationError, initialize_firebase_admin
from app.routers import auth_customer, auth_owner, customer, public, shop_admin


def create_app() -> FastAPI:
    settings = get_settings()
    if settings.FIREBASE_ADMIN_CREDENTIALS_PATH.strip() or settings.GOOGLE_APPLICATION_CREDENTIALS.strip():
        initialize_firebase_admin()
    app = FastAPI(
        title=settings.APP_NAME,
        version="0.1.0-phase1",
        docs_url="/docs" if settings.APP_ENV in ("development", "test") else None,
        redoc_url=None,
    )
    app.include_router(public.router)
    app.include_router(auth_owner.router)
    app.include_router(auth_customer.router)
    app.include_router(customer.router)
    app.include_router(shop_admin.router)
    return app


app = create_app()
