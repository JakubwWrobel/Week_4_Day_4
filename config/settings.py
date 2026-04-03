from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator


class Settings(BaseSettings):
    # API Keys & URLs - required
    openrouter_api_key: str = Field(alias="OPENROUTER_API_KEY")
    verify_api_key: str = Field(alias="VERIFY_API_KEY")
    verify_url: str = Field(default="https://hub.ag3nts.org/verify", alias="VERIFY_URL")
    zmail_url: str = Field(default="https://hub.ag3nts.org/api/zmail", alias="ZMAIL_URL")
    shell_url: str = Field(default="https://hub.ag3nts.org/api/shell", alias="SHELL_URL")
    data_url: str = Field(default="https://hub.ag3nts.org/data/{VERIFY_API_KEY}/drone.png", alias="DATA_URL")
    natan_notes_url: str = Field(default="https://hub.ag3nts.org/dane/natan_notes.zip", alias="NATAN_NOTES_URL")

    # Model config
    model: str = Field(default="google/gemini-2.5-flash", alias="MODEL")
    vision_model: str = Field(default="google/gemini-2.5-flash", alias="VISION_MODEL")

    # Paths
    project_root: Path = Field(default_factory=lambda: Path(__file__).parent.parent)
    playground_path: Optional[Path] = None
    png_path: Optional[Path] = None
    filtered_data_dir: Optional[Path] = None
    natan_notes_dir: Optional[Path] = None


    # Agent config
    max_steps: int = Field(default=50, alias="MAX_STEPS")
    api_timeout: int = Field(default=30)

    #Logs directory
    logs_dir: str = Field(default="logs", alias="LOGS_DIR")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    log_categories: list[str] = Field(default=["WARN", "ERRO", "CRIT"], alias="LOG_CATEGORIES")


    # Env file - absolute path to the .env file
    model_config = SettingsConfigDict(
        env_file="/Users/jakubwrobel/AI_DEVS4_ZADANIA/.env", 
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    def __init__(self, **data):
        super().__init__(**data)
        # Compute paths if not provided
        if self.playground_path is None:
            self.playground_path = self.project_root.parent.parent / "playground"
        
        if self.png_path is None:
            self.png_path = self.project_root / "workspace"
            
        if self.filtered_data_dir is None:
            self.filtered_data_dir = self.project_root / "workspace" / "filtered"
            
        if self.natan_notes_dir is None:
            self.natan_notes_dir = self.project_root / "natan_notes"

    @field_validator("playground_path", mode="before")
    @classmethod
    def compute_playground_path(cls, v, info):
        if v is None:
            # Will be set in __init__ after project_root is available
            return None
        return Path(v)


# Single instance - lazily loaded
_settings_instance: Optional[Settings] = None

def get_settings() -> Settings:
    global _settings_instance
    if _settings_instance is None:
        _settings_instance = Settings()
    return _settings_instance

# For convenience
settings = get_settings()
