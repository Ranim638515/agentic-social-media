from typing import Literal

from pydantic import BaseModel, Field


class VisualIdentity(BaseModel):
    colors: list[str] = Field(default_factory=list, description="Couleurs HEX (#RRGGBB) si connues.")
    style: str = ""


class BrandProfile(BaseModel):
    brand_name: str = ""
    sector: str = ""
    products_or_services: list[str] = Field(default_factory=list)
    value_proposition: str = ""
    audience: str = ""
    tone: str = ""
    languages: list[str] = Field(default_factory=list)
    visual_identity: VisualIdentity = Field(default_factory=VisualIdentity)
    forbidden_claims: list[str] = Field(default_factory=list)


class TrendItem(BaseModel):
    title: str
    description: str
    why_relevant: str
    source_url: str = ""


class ContentIdea(BaseModel):
    pillar: str
    idea: str
    format: str = Field(description="Ex: carrousel, reel, image, story")
    hook: str
    platforms: list[str] = Field(default_factory=list, description="Ex: ['instagram', 'facebook']")


class ResearchReport(BaseModel):
    sector_trends: list[TrendItem] = Field(default_factory=list)
    audience_insights: list[str] = Field(default_factory=list)
    content_angles: list[ContentIdea] = Field(default_factory=list)
    seasonal_or_timely_hooks: list[str] = Field(default_factory=list)
    trending_keywords_and_topics: list[str] = Field(default_factory=list)
    competitor_opportunities: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


class ContentPlanItem(BaseModel):
    slot_index: int
    scheduled_date: str = Field(description="Date au format YYYY-MM-DD")
    recommended_time: str = "18:00"
    platform: Literal["instagram", "facebook"]
    format: str = Field(description="Ex: carrousel, reel, image, story")
    pillar: str
    topic: str
    objective: str = Field(description="Ex: notoriete, engagement, education, conversion")
    angle: str
    key_message: str = ""
    cta_direction: str = ""
    visual_brief: str = ""


class ContentPlan(BaseModel):
    campaign_summary: str
    editorial_pillars: list[str] = Field(default_factory=list)
    posting_cadence: str
    start_date: str
    posts_per_week: int
    weeks: int
    items: list[ContentPlanItem] = Field(default_factory=list)


class PostDraft(BaseModel):
    platform: Literal["instagram", "facebook"]
    format: str = "image"
    title: str
    hook: str = ""
    caption: str
    cta: str
    hashtags: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    visual_prompt_hint: str = ""
    language: str = "fr"
    seo_notes: list[str] = Field(default_factory=list)


class VisualPromptSpec(BaseModel):
    image_prompt: str = Field(description="Detailed English commercial photography prompt, no text or watermarks")
    video_scene_1_prompt: str = Field(default="", description="Opening lifestyle shot prompt in English")
    video_scene_2_prompt: str = Field(default="", description="Hero product close-up prompt in English")


class VisualAsset(BaseModel):
    platform: Literal["instagram", "facebook"] = "instagram"
    media_type: Literal["image", "video"] = "image"
    format: str = "image"
    aspect_ratio: str = "1:1"
    width: int = 1080
    height: int = 1080
    duration_seconds: float = 0.0
    prompt_used: str = ""
    file_path: str = ""
    image_url: str = ""
    video_url: str = ""
    colors_used: list[str] = Field(default_factory=list)
    provider: str = "local"
    status: Literal["ready", "failed"] = "ready"
    error: str = ""


class QualityIssue(BaseModel):
    category: str
    severity: Literal["low", "medium", "high"] = "medium"
    message: str
    target: Literal["content", "visual"] = "content"


class QualityReport(BaseModel):
    score: int = Field(ge=0, le=100)
    brand_alignment: int = Field(default=80, ge=0, le=100)
    factual_accuracy: bool = True
    meta_compliance: bool = True
    visual_coherence: int = Field(default=80, ge=0, le=100)
    issues: list[QualityIssue] = Field(default_factory=list)
    revision_instructions: str = ""
    revision_target: Literal["none", "content", "visual", "both"] = "none"
    decision: Literal["accept", "revise"] = "accept"


class PlatformPublicationResult(BaseModel):
    platform: Literal["instagram", "facebook"]
    status: Literal["published", "scheduled", "failed", "skipped"]
    external_post_id: str = ""
    published_at: str = ""
    error: str = ""


class PublicationResults(BaseModel):
    post_id: str = ""
    approved_version: int = 1
    results: list[PlatformPublicationResult] = Field(default_factory=list)


class PlatformMetrics(BaseModel):
    platform: Literal["instagram", "facebook"]
    external_post_id: str = ""
    reach: int = 0
    impressions: int = 0
    likes: int = 0
    comments: int = 0
    shares: int = 0
    saves: int = 0
    clicks: int = 0
    engagement_rate: float = 0.0
    unavailable_metrics: list[str] = Field(default_factory=list)


class AnalyticsReport(BaseModel):
    campaign_id: str = ""
    post_id: str = ""
    platforms: list[PlatformMetrics] = Field(default_factory=list)
    total_reach: int = 0
    total_impressions: int = 0
    total_engagement: int = 0
    average_engagement_rate: float = 0.0
    summary: str = ""


class LearningRecommendation(BaseModel):
    category: str
    insight: str
    recommendation: str
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    applicable_platforms: list[str] = Field(default_factory=list)


class LearningReport(BaseModel):
    top_performing_formats: list[str] = Field(default_factory=list)
    top_performing_pillars: list[str] = Field(default_factory=list)
    recommendations: list[LearningRecommendation] = Field(default_factory=list)
    memory_summary: str = ""
