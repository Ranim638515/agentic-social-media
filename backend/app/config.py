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

    tavily_api_key: str = ""

    model_config = SettingsConfigDict(env_file="../.env", extra="ignore")


settings = Settings()