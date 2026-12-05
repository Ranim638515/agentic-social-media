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
