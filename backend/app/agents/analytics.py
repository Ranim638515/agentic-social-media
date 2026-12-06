from app.schemas import AnalyticsReport, PlatformMetrics
from app.state import PostState
from app.tools.meta_api import fetch_post_insights


def analytics(state: PostState) -> dict:
    """Agent 9 (Emna) : recupere et analyse les performances."""
    pub_results = state.get("publication_results") or {}
    items = pub_results.get("results") or []
    accounts = state.get("social_accounts") or {}

    platform_metrics: list[PlatformMetrics] = []
    total_reach = 0
    total_impressions = 0
    total_engagement = 0

    for item in items:
        if item.get("status") != "published" or not item.get("external_post_id"):
            continue
        platform = item["platform"]
        ext_post_id = item["external_post_id"]
        token = (accounts.get(platform) or {}).get("access_token") or ""

        raw = fetch_post_insights(
            platform=platform,
            external_post_id=ext_post_id,
            access_token=token,
        )
        engagement = raw["likes"] + raw["comments"] + raw["shares"] + raw["saves"] + raw["clicks"]
        reach = raw["reach"]
        eng_rate = round((engagement / reach) * 100, 2) if reach > 0 else 0.0

        total_reach += reach
        total_impressions += raw["impressions"]
        total_engagement += engagement

        platform_metrics.append(
            PlatformMetrics(
                platform=platform,
                external_post_id=ext_post_id,
                reach=reach,
                impressions=raw["impressions"],
                likes=raw["likes"],
                comments=raw["comments"],
                shares=raw["shares"],
                saves=raw["saves"],
                clicks=raw["clicks"],
                engagement_rate=eng_rate,
                unavailable_metrics=raw.get("unavailable_metrics") or [],
            )
        )

    avg_rate = round((total_engagement / total_reach) * 100, 2) if total_reach > 0 else 0.0
    summary = (
        f"{len(platform_metrics)} publication(s) analysee(s) : "
        f"{total_reach} personnes touchees, taux d'engagement moyen {avg_rate}%."
        if platform_metrics
        else "Aucune publication publiee a analyser pour le moment."
    )

    report = AnalyticsReport(
        campaign_id=str(state.get("campaign_id") or ""),
        post_id=str(state.get("post_id") or pub_results.get("post_id") or ""),
        platforms=platform_metrics,
        total_reach=total_reach,
        total_impressions=total_impressions,
        total_engagement=total_engagement,
        average_engagement_rate=avg_rate,
        summary=summary,
    )
    return {"analytics_report": report.model_dump()}
