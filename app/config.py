from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    jsearch_api_key: str = ""
    adzuna_app_id: str = ""
    adzuna_app_key: str = ""
    apify_token: str = ""
    sendgrid_api_key: str = ""
    alert_from_email: str = ""
    alert_to_email: str = ""

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "deepseek-r1-distill-qwen-7b"

    strong_threshold: int = 85
    maybe_threshold: int = 70
    apify_monthly_budget: float = 4.50

    database_url: str = "sqlite:////data/jobs.db"
    resume_dir: str = "/data/resume"


settings = Settings()
