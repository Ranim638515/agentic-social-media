import re
from typing import Annotated, Any, Literal

from pydantic import AliasChoices, BaseModel, BeforeValidator, Field, model_validator


def _coerce_str_list(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        parts = [p.strip(" -•\t\r") for p in re.split(r"[\n;]+|,\s+", v) if p.strip(" -•\t\r")]
        return parts if len(parts) > 1 else ([v.strip()] if v.strip() else [])
    if isinstance(v, dict):
        return [str(val).strip() for val in v.values() if val not in (None, "")]
    if isinstance(v, list):
        out: list[str] = []
        for item in v:
            if item in (None, ""):
                continue
            if isinstance(item, dict):
                val = item.get("title") or item.get("name") or item.get("text") or next(iter(item.values()), "")
                if val:
                    out.append(str(val).strip())
            else:
                s = str(item).strip()
                if s:
                    out.append(s)
        return out
    return [str(v)]


def _coerce_obj_list(v: Any, str_key: str = "title") -> list[Any]:
    if v is None:
        return []
    if isinstance(v, dict):
        return [v]
    if isinstance(v, str):
        return [{str_key: v.strip()}] if v.strip() else []
    if isinstance(v, list):
        return [{str_key: x.strip()} if isinstance(x, str) else x for x in v if x not in (None, "")]
    return []


def _coerce_platform(v: Any) -> str:
    s = str(v or "instagram").strip().lower()
    if "facebook" in s or s == "fb":
        return "facebook"
    if "instagram" in s or s == "ig":
        return "instagram"
    return s


StrList = Annotated[list[str], BeforeValidator(_coerce_str_list)]
PlatformStr = Annotated[Literal["instagram", "facebook"], BeforeValidator(_coerce_platform)]


class VisualIdentity(BaseModel):
    colors: StrList = Field(default_factory=list, description="Couleurs HEX (#RRGGBB) si connues.")
    style: str = ""


class BrandProfile(BaseModel):
    brand_name: str = ""
    sector: str = ""
    products_or_services: StrList = Field(default_factory=list)
    value_proposition: str = ""
    audience: str = ""
    tone: str = ""
    languages: StrList = Field(default_factory=list)
    visual_identity: VisualIdentity = Field(default_factory=VisualIdentity)
    forbidden_claims: StrList = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _coerce_brand(cls, data: Any) -> Any:
        if isinstance(data, dict) and isinstance(data.get("visual_identity"), str):
            raw = data["visual_identity"]
            hexes = re.findall(r"#[0-9A-Fa-f]{6}", raw)
            data = {**data, "visual_identity": {"colors": hexes, "style": raw}}
        return data


class TrendItem(BaseModel):
    title: str = ""
    description: str = ""
    why_relevant: str = ""
    source_url: str = ""


class ContentIdea(BaseModel):
    pillar: str = Field(default="Decouverte", validation_alias=AliasChoices("pillar", "pilliar", "pilier", "theme"))
    idea: str = ""
    format: str = Field(default="image", description="Ex: carrousel, reel, image, story")
    hook: str = ""
    platforms: StrList = Field(default_factory=list, description="Ex: ['instagram', 'facebook']")


class ResearchReport(BaseModel):
    sector_trends: list[TrendItem] = Field(default_factory=list)
    audience_insights: StrList = Field(default_factory=list)
    content_angles: list[ContentIdea] = Field(default_factory=list)
    seasonal_or_timely_hooks: StrList = Field(default_factory=list)
    trending_keywords_and_topics: StrList = Field(default_factory=list)
    competitor_opportunities: StrList = Field(default_factory=list)
    sources: StrList = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _coerce_nested(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        if "sector_trends" in out:
            out["sector_trends"] = _coerce_obj_list(out["sector_trends"], "title")
        if "content_angles" in out:
            out["content_angles"] = _coerce_obj_list(out["content_angles"], "idea")
        return out


class ContentPlanItem(BaseModel):
    slot_index: int = 1
    scheduled_date: str = Field(default="", description="Date au format YYYY-MM-DD")
    recommended_time: str = "18:00"
    platform: PlatformStr = "instagram"
    format: str = Field(default="image", description="Ex: carrousel, reel, image, story")
    pillar: str = Field(default="Decouverte", validation_alias=AliasChoices("pillar", "pilliar", "pilier"))
    topic: str = ""
    objective: str = Field(default="engagement", description="Ex: notoriete, engagement, education, conversion")
    angle: str = ""
    key_message: str = ""
    cta_direction: str = ""
    visual_brief: str = ""


class ContentPlan(BaseModel):
    campaign_summary: str = ""
    editorial_pillars: StrList = Field(default_factory=list)
    posting_cadence: str = ""
    start_date: str = ""
    posts_per_week: int = 3
    weeks: int = 1
    items: list[ContentPlanItem] = Field(default_factory=list)

    @model_validator(mode="before")
    @classmethod
    def _coerce_items(cls, data: Any) -> Any:
        if isinstance(data, dict) and "items" in data:
            data = {**data, "items": _coerce_obj_list(data["items"], "topic")}
        return data


class PostDraft(BaseModel):
    platform: PlatformStr
    format: str = "image"
    title: str = ""
    hook: str = ""
    caption: str = ""
    cta: str = ""
    hashtags: StrList = Field(default_factory=list)
    keywords: StrList = Field(default_factory=list)
    visual_prompt_hint: str = ""
    language: str = "fr"
    seo_notes: StrList = Field(default_factory=list)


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
    category: str = "general"
    severity: Literal["low", "medium", "high"] = "medium"
    message: str = ""
    target: Literal["content", "visual"] = "content"

    @model_validator(mode="before")
    @classmethod
    def _coerce_issue(cls, data: Any) -> Any:
        if isinstance(data, dict):
            out = dict(data)
            sev = str(out.get("severity") or "medium").strip().lower()
            out["severity"] = sev if sev in {"low", "medium", "high"} else "medium"
            tgt = str(out.get("target") or "content").strip().lower()
            out["target"] = tgt if tgt in {"content", "visual"} else "content"
            return out
        return data


def _coerce_score(v: Any, default: int = 80) -> int:
    try:
        num = float(v)
        if 0 < num <= 1.0:
            num *= 100
        return max(0, min(100, int(round(num))))
    except (TypeError, ValueError):
        return default


class QualityReport(BaseModel):
    score: int = Field(default=80, ge=0, le=100)
    brand_alignment: int = Field(default=80, ge=0, le=100)
    factual_accuracy: bool = True
    meta_compliance: bool = True
    visual_coherence: int = Field(default=80, ge=0, le=100)
    issues: list[QualityIssue] = Field(default_factory=list)
    revision_instructions: str = ""
    revision_target: Literal["none", "content", "visual", "both"] = "none"
    decision: Literal["accept", "revise"] = "accept"

    @model_validator(mode="before")
    @classmethod
    def _coerce_report(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        for fld in ("score", "brand_alignment", "visual_coherence"):
            if fld in out:
                out[fld] = _coerce_score(out[fld], 80)
        if "issues" in out:
            out["issues"] = _coerce_obj_list(out["issues"], "message")
        if isinstance(out.get("revision_instructions"), list):
            out["revision_instructions"] = "; ".join(str(x) for x in out["revision_instructions"] if x)
        dec = str(out.get("decision") or "accept").strip().lower()
        out["decision"] = "revise" if "revise" in dec or "revis" in dec else "accept"
        rt = str(out.get("revision_target") or "none").strip().lower()
        out["revision_target"] = rt if rt in {"none", "content", "visual", "both"} else "none"
        return out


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
    category: str = "optimization"
    insight: str = ""
    recommendation: str = ""
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)
    applicable_platforms: StrList = Field(default_factory=list)


class LearningReport(BaseModel):
    top_performing_formats: StrList = Field(default_factory=list)
    top_performing_pillars: StrList = Field(default_factory=list)
    recommendations: list[LearningRecommendation] = Field(default_factory=list)
    memory_summary: str = ""

    @model_validator(mode="before")
    @classmethod
    def _coerce_learning(cls, data: Any) -> Any:
        if isinstance(data, dict) and "recommendations" in data:
            return {**data, "recommendations": _coerce_obj_list(data["recommendations"], "recommendation")}
        return data
