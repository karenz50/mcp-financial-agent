from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    sec_user_agent: str = ""
    agent_model: str = "claude-opus-5-5"
    judge_model: str = "claude-haiku-5-5"
    cache_dir: Path = Path("data/cache")
    agent_max_turns: int = 20
    eval_min_accuracy: float = 0.8
    cors_origins: list[str] = ["*"]
