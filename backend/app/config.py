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
    image_provider: str = "pollinations"  # pollinations | together | fal | local | openai | gemini
    image_api_key: str = ""
    media_dir: str = "media"

    # fal.ai PRO (FLUX.1.1 Pro + Kling / Wan 2.1 Video)
    fal_api_key: str = ""
    fal_image_model: str = "fal-ai/flux-pro/v1.1"
    fal_video_model: str = "fal-ai/wan-i2v"

    # Together AI (FLUX.1-schnell-Free)
    together_api_key: str = ""
    together_image_model: str = "black-forest-labs/FLUX.1-schnell-Free"

    # ComfyUI distant gratuit (ex. Kaggle T4 x2 ou Google Colab via tunnel cloudflared)
    comfyui_url: str = ""
    comfyui_image_ckpt: str = ""
    comfyui_video_ckpt: str = ""

    # Creatomate API v2 (Motion Graphics / Reels / Videos automatises)
    creatomate_api_key: str = ""
    creatomate_template_id: str = ""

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