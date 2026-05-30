from pydantic_settings import BaseSettings
from pathlib import Path


class Settings(BaseSettings):
    # App
    app_env: str = "development"
    debug: bool = True

    # Database
    database_url: str = "postgresql://cnc_user:cnc_password@localhost:5432/cnc_platform"

    # Security
    secret_key: str = "dev-secret-key-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 24 hours

    # File storage
    upload_dir: str = "data/uploads"
    max_file_size_mb: int = 100

    class Config:
        env_file = ".env"
        extra = "ignore"

    @property
    def step_upload_dir(self) -> Path:
        return Path(self.upload_dir) / "step_files"

    @property
    def drawing_upload_dir(self) -> Path:
        return Path(self.upload_dir) / "drawings"

    @property
    def max_file_size_bytes(self) -> int:
        return self.max_file_size_mb * 1024 * 1024


settings = Settings()
