from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5433/social_ai"
    secret_key: str = "change_me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60

    llm_provider: str = "openai"
    llm_api_key: str = ""
    llm_model: str = ""
    llm_timeout: int = 90
    ollama_base_url: str = "http://localhost:11434"

    tavily_api_key: str = ""

    # Visuels & Media (Agent 5)
    image_provider: str = "local"  # local | openai
    image_api_key: str = ""
    media_dir: str = "media"

    # Celery + Redis (Agents 8 & 9)
    redis_url: str = "redis://localhost:6379/0"

    # Meta Graph API (Agents 8 & 9)
    meta_app_id: str = ""
    meta_app_secret: str = ""
    meta_graph_version: str = "v21.0"
    meta_mock_mode: bool = True

    # Boucle qualite (Agent 7)
    max_quality_revisions: int = 2

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")


settings = Settings()