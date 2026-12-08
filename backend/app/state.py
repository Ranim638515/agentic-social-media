from typing import TypedDict, Optional


class PostState(TypedDict, total=False):
    """Etat partage entre tous les agents."""

    # Entree
    tenant_id: str
    campaign_goal: str
    business_description: str
    start_date: str          # format YYYY-MM-DD
    posts_per_week: int      # defaut 4 (applique par l'agent 3)
    weeks: int               # defaut 1 (applique par l'agent 3)

    # Ranim
    brand_profile: dict
    research_report: dict
    brand_memory: list
    content_plan: dict
    current_item: dict
    post_draft: dict

    # Emna
    visual_asset: dict
    quality_report: dict
    decision: str            # "accept" ou "revise"
    revision_count: int      # compteur de boucle qualite (max_quality_revisions)
    revision_target: str     # "content" | "visual" | "both" | ""
    publication_results: dict
    analytics_report: dict
    recommendations: dict

    # Contexte base de donnees / orchestration
    campaign_id: str
    post_id: str
    target_platforms: list[str]
    scheduled_at: str
    image_provider: str      # optionnel : local | pollinations | openai | gemini
    requested_format: str    # optionnel : image | carrousel | reel | video | story
    format_plan: list[str]   # optionnel : ex. ["image", "video", "image"]
    skip_llm_prompt: bool    # optionnel : reutilise visual_prompt_hint sans appel LLM extra
    fast_quality_audit: bool # optionnel : audit deterministe rapide sur lots multi-posts

    # Validation humaine
    approval_status: str     # "approved", "edited", "revision", "rejected"
    approved_version: Optional[int]
    human_feedback: str