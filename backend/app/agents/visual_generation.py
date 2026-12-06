from app.config import settings
from app.schemas import VisualAsset
from app.state import PostState
from app.tools.image_generator import (
    generate_local_branded_image,
    generate_openai_image,
    resolve_dimensions,
)


def _build_visual_prompt(
    post_draft: dict,
    current_item: dict,
    brand_profile: dict,
    quality_report: dict,
    aspect_ratio: str,
) -> tuple[str, list[str]]:
    """Construit un prompt visuel structure a partir du texte et de l'identite de marque."""
    visual_identity = brand_profile.get("visual_identity") or {}
    colors = list(visual_identity.get("colors") or [])
    style = visual_identity.get("style") or "Moderne, epure et professionnel"
    brand_name = brand_profile.get("brand_name") or ""
    sector = brand_profile.get("sector") or ""

    hint = (
        post_draft.get("visual_prompt_hint")
        or current_item.get("visual_brief")
        or post_draft.get("title")
        or "Visuel promotionnel de marque"
    )
    platform = post_draft.get("platform") or current_item.get("platform") or "instagram"

    parts = [
        f"Visuel social media pour {platform} (ratio {aspect_ratio}).",
        f"Sujet : {hint}.",
        f"Style artistique : {style}.",
    ]
    if brand_name or sector:
        parts.append(f"Marque : {brand_name} ({sector}).")
    if colors:
        parts.append(f"Palette de couleurs obligatoire : {', '.join(colors)}.")
    if quality_report.get("revision_instructions") and quality_report.get("revision_target") in {"visual", "both"}:
        parts.append(f"Corrections demandees : {quality_report['revision_instructions']}.")

    return " ".join(parts), colors


def visual_generation(state: PostState, max_retries: int = 2) -> dict:
    """Agent 5 (Emna) : cree les visuels de la publication."""
    post_draft = state.get("post_draft") or {}
    current_item = state.get("current_item") or {}
    if not post_draft and not current_item:
        raise ValueError("post_draft et current_item sont vides : impossible de generer un visuel")

    brand_profile = state.get("brand_profile") or {}
    quality_report = state.get("quality_report") or {}
    tenant_id = str(state.get("tenant_id") or "default")

    platform = post_draft.get("platform") or current_item.get("platform") or "instagram"
    post_format = post_draft.get("format") or current_item.get("format") or "image"
    aspect_ratio, width, height = resolve_dimensions(platform, post_format)

    prompt_used, colors = _build_visual_prompt(
        post_draft=post_draft,
        current_item=current_item,
        brand_profile=brand_profile,
        quality_report=quality_report,
        aspect_ratio=aspect_ratio,
    )

    provider = (settings.image_provider or "local").strip().lower()
    last_error = ""

    for attempt in range(max_retries + 1):
        try:
            if provider == "openai":
                file_path = generate_openai_image(prompt_used, tenant_id, aspect_ratio)
            else:
                file_path = generate_local_branded_image(
                    tenant_id=tenant_id,
                    title=post_draft.get("title") or current_item.get("topic") or "Publication",
                    hook=post_draft.get("hook") or post_draft.get("cta") or "",
                    brand_name=brand_profile.get("brand_name") or "Brand",
                    colors=colors,
                    platform=platform,
                    aspect_ratio=aspect_ratio,
                    width=width,
                    height=height,
                )

            rel_url = "/" + str(file_path).replace("\\", "/")
            asset = VisualAsset(
                platform=platform if platform in {"instagram", "facebook"} else "instagram",
                format=post_format,
                aspect_ratio=aspect_ratio,
                width=width,
                height=height,
                prompt_used=prompt_used,
                file_path=str(file_path),
                image_url=rel_url,
                colors_used=colors,
                provider=provider,
                status="ready",
            )
            return {"visual_asset": asset.model_dump()}
        except Exception as exc:
            last_error = f"Tentative {attempt + 1}/{max_retries + 1} echouee : {exc}"

    failed_asset = VisualAsset(
        platform=platform if platform in {"instagram", "facebook"} else "instagram",
        format=post_format,
        aspect_ratio=aspect_ratio,
        width=width,
        height=height,
        prompt_used=prompt_used,
        colors_used=colors,
        provider=provider,
        status="failed",
        error=last_error or "Echec de generation visuelle",
    )
    return {"visual_asset": failed_asset.model_dump()}
