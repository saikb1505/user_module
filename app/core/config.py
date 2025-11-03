# app/core/config.py
import os
from functools import lru_cache
from typing import List, Optional

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # app
    app_name: str = "FastAPI Starter"
    debug: bool = False
    environment: str = "development"  # dev/test/staging/prod

    # database (declare this so env var DATABASE_URL maps cleanly)
    # Use str to avoid strict URL parsing issues; if you prefer stricter validation,
    # change to pydantic.AnyUrl but ensure your DB URL scheme is recognized.
    database_url: str = Field(..., env="DATABASE_URL")

    # jwt
    jwt_secret_key: str = Field(..., env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field("HS256", env="JWT_ALGORITHM")
    access_token_expire_minutes: int = Field(60, env="ACCESS_TOKEN_EXPIRE_MINUTES")

    # admin bootstrap (optional)
    admin_email: Optional[str] = Field(None, env="ADMIN_EMAIL")
    admin_password: Optional[str] = Field(None, env="ADMIN_PASSWORD")

    # extra
    cors_origins: List[str] = Field(default_factory=list, env="CORS_ORIGINS")

    # Note: using _env_file when constructing Settings is the recommended way to point
    # to a particular .env file. You can also set env vars directly in the environment.

    class Config:
        # This inner Config is supported for BaseSettings from pydantic-settings;
        # but we'll pass _env_file when instantiating for clarity.
        case_sensitive = False


@lru_cache()
def get_settings() -> Settings:
    """
    Loads settings with optional environment-specific .env files.
    Priority:
      1) If APP_ENV is set and .env.<APP_ENV> exists -> use it
      2) Else if .env exists -> use it
      3) Else rely on environment variables only
    """
    env = os.getenv("APP_ENV", "development").lower()
    env_file_candidate = f".env.{env}"
    if os.path.exists(env_file_candidate):
        return Settings(_env_file=env_file_candidate)
    if os.path.exists(".env"):
        return Settings(_env_file=".env")
    return Settings()  # read from system environment variables only
