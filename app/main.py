# app/main.py
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
import logging

from app.core.config import get_settings
from app.db.base import Base
from app.db import session as db_session
from app.api.v1 import auth_routes, user_routes, product_routes
from app.schemas.user import UserCreate        # <<-- needed
# NOTE: we import RoleEnum inside startup to avoid circular import at module load

settings = get_settings()

logger = logging.getLogger("uvicorn.error")

# create app
app = FastAPI(title=settings.app_name, debug=settings.debug)

# mount routers (versioned)
app.include_router(auth_routes.router, prefix="/api/v1")
app.include_router(user_routes.router, prefix="/api/v1")
app.include_router(product_routes.router, prefix="/api/v1")

# CORS (only if needed)
if settings.cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

# Create DB tables in dev (for production prefer Alembic migrations)
@app.on_event("startup")
def on_startup():
    # Create tables if they don't exist (quick dev convenience)
    try:
        Base.metadata.create_all(bind=db_session.engine)
        logger.info("Database tables ensured (create_all).")
    except Exception as exc:
        logger.exception("Failed to create database tables on startup: %s", exc)

    # Optionally create admin user if env provides credentials
    if settings.admin_email and settings.admin_password:
        # Acquire a short-lived DB session for bootstrap and ensure it's closed
        db: Session = next(db_session.get_db())
        try:
            # import inside function to avoid import cycles on startup
            from app.services.user_service import get_user_by_email, create_user
            from app.db.models.user import RoleEnum

            existing = get_user_by_email(db, settings.admin_email)
            if not existing:
                admin_data = {
                    "email": settings.admin_email,
                    "password": settings.admin_password,
                    "full_name": "Administrator",
                }
                admin_in = UserCreate(**admin_data)
                create_user(db, admin_in, role=RoleEnum.admin)
                logger.info("Admin user created: %s", settings.admin_email)
        except Exception as exc:
            logger.exception("Failed to bootstrap admin user: %s", exc)
        finally:
            # ensure the session is closed
            db.close()


@app.on_event("shutdown")
def on_shutdown():
    # place clean shutdown logic here (close connections, flush telemetry)
    logger.info("Shutting down application.")
