import json

from app import llm_client
from app.config import settings
from app.schemas import VisualAsset, VisualPromptSpec
from app.state import PostState
from app.tools.image_generator import (
    generate_fal_image,
    generate_gemini_imagen,
    generate_local_branded_image,
    generate_openai_image,
    generate_pollinations_image,
    generate_together_image,
    resolve_dimensions,
)
from app.tools.video_generator import (
    generate_fal_ai_video,
    generate_local_branded_video,
    resolve_video_dimensions,
)

PROMPT_CRAFTER_SYSTEM = """You are an expert Creative Director & AI Photography Prompt Engineer.
Given a social media post draft and brand visual identity, produce ultra-detailed English prompts
for an AI image generator (Flux / Pollinations / DALL-E 3 / Imagen).
Rules:
- Translate everything into vivid, photorealistic English photography instructions.
- Describe the exact subject, physical environment, props, camera angle, lens (e.g. 50mm f/1.8), lighting (warm sunlight, studio softbox), textures, and brand color mood.
- STRICTLY forbid any text, letters, logos, labels, or watermarks inside the generated image ('no text, no words, no watermark').
- For video reels, write 2 complementary visual scenes: scene 1 (lifestyle opening shot) and scene 2 (hero product close-up)."""


def _build_visual_prompt(
    post_draft: dict,
    current_item: dict,
    brand_profile: dict,
    quality_report: dict,
    aspect_ratio: str,
    media_type: str,
) -> tuple[str, str, str, list[str]]:
    """Construit le prompt visuel (enrichi via LLM Groq/OpenAI/Gemini si configure)."""
    visual_identity = brand_profile.get("visual_identity") or {}
    colors = list(visual_identity.get("colors") or [])
    style = visual_identity.get("style") or "Editorial commercial photography, natural sunlight, shallow depth of field"
    brand_name = brand_profile.get("brand_name") or ""
    sector = brand_profile.get("sector") or ""

    hint = (
        post_draft.get("visual_prompt_hint")
        or current_item.get("visual_brief")
        or post_draft.get("title")
        or "Luxury lifestyle product photography"
    )
    platform = post_draft.get("platform") or current_item.get("platform") or "instagram"
    kind_label = "cinematic lifestyle photography for vertical video" if media_type == "video" else "editorial photography"

    fallback_parts = [
        f"High-end {kind_label} for {platform} ({aspect_ratio}).",
        f"Subject: {hint}.",
        f"Style: {style}.",
    ]
    if brand_name or sector:
        fallback_parts.append(f"Brand: {brand_name} ({sector}).")
    if colors:
        fallback_parts.append(f"Color mood: {', '.join(colors)}.")
    if quality_report.get("revision_instructions") and quality_report.get("revision_target") in {"visual", "both"}:
        fallback_parts.append(f"Adjustments: {quality_report['revision_instructions']}.")
    fallback_parts.append("No text, no words, no watermark, ultra detailed, 8k photorealistic.")
    fallback_prompt = " ".join(fallback_parts)

    # Si un LLM reel (ex. Groq, OpenAI, Gemini, Ollama) est configure, generer un prompt studio en anglais
    llm_configured = bool(settings.llm_api_key) or settings.llm_provider.lower() == "ollama"
    if llm_configured:
        try:
            user_ctx = json.dumps(
                {
                    "platform": platform,
                    "aspect_ratio": aspect_ratio,
                    "media_type": media_type,
                    "brand_name": brand_name,
                    "sector": sector,
                    "colors": colors,
                    "style": style,
                    "title": post_draft.get("title") or "",
                    "caption": (post_draft.get("caption") or "")[:300],
                    "visual_hint": hint,
                    "revision_feedback": quality_report.get("revision_instructions") or "",
                },
                ensure_ascii=False,
            )
            spec = llm_client.ask_json(PROMPT_CRAFTER_SYSTEM, user_ctx, VisualPromptSpec)
            return (
                spec.image_prompt or fallback_prompt,
                spec.video_scene_1_prompt or spec.image_prompt or fallback_prompt,
                spec.video_scene_2_prompt or spec.image_prompt or fallback_prompt,
                colors,
            )
        except Exception:
            pass

    return fallback_prompt, "", "", colors


def visual_generation(state: PostState, max_retries: int = 2) -> dict:
    """Agent 5 (Emna) : cree les visuels (images magazine IA ou videos MP4 Ken Burns) de la publication."""
    post_draft = state.get("post_draft") or {}
    current_item = state.get("current_item") or {}
    if not post_draft and not current_item:
        raise ValueError("post_draft et current_item sont vides : impossible de generer un visuel")

    brand_profile = state.get("brand_profile") or {}
    quality_report = state.get("quality_report") or {}
    tenant_id = str(state.get("tenant_id") or "default")

    platform = post_draft.get("platform") or current_item.get("platform") or "instagram"
    post_format = (
        state.get("requested_format")
        or post_draft.get("format")
        or current_item.get("format")
        or "image"
    ).strip().lower()
    provider = (state.get("image_provider") or settings.image_provider or "local").strip().lower()

    is_video = post_format in {"reel", "video", "story"} or provider == "video"
    media_type = "video" if is_video else "image"

    if is_video:
        aspect_ratio, width, height = resolve_video_dimensions(platform, post_format)
    else:
        aspect_ratio, width, height = resolve_dimensions(platform, post_format)

    prompt_used, s1_prompt, s2_prompt, colors = _build_visual_prompt(
        post_draft=post_draft,
        current_item=current_item,
        brand_profile=brand_profile,
        quality_report=quality_report,
        aspect_ratio=aspect_ratio,
        media_type=media_type,
    )

    title = post_draft.get("title") or current_item.get("topic") or "Nouvelle publication"
    hook = post_draft.get("hook") or ""
    cta = post_draft.get("cta") or ""
    pillar = current_item.get("pillar") or ""
    brand_name = brand_profile.get("brand_name") or "Brand"

    last_error = ""

    for attempt in range(max_retries + 1):
        try:
            if is_video:
                duration_sec = 5.0
                if provider == "fal":
                    video_path, poster_path = generate_fal_ai_video(
                        tenant_id=tenant_id,
                        prompt=prompt_used,
                        aspect_ratio=aspect_ratio,
                    )
                else:
                    video_path, poster_path = generate_local_branded_video(
                        tenant_id=tenant_id,
                        title=title,
                        hook=hook,
                        cta=cta,
                        pillar=pillar,
                        brand_name=brand_name,
                        colors=colors,
                        platform=platform,
                        aspect_ratio=aspect_ratio,
                        width=width,
                        height=height,
                        duration_seconds=duration_sec,
                        provider=provider,
                        prompt=prompt_used,
                        scene1_prompt=s1_prompt,
                        scene2_prompt=s2_prompt,
                    )
                video_url = "/" + str(video_path).replace("\\", "/")
                poster_url = "/" + str(poster_path).replace("\\", "/")
                asset = VisualAsset(
                    platform=platform if platform in {"instagram", "facebook"} else "instagram",
                    media_type="video",
                    format=post_format,
                    aspect_ratio=aspect_ratio,
                    width=width,
                    height=height,
                    duration_seconds=duration_sec,
                    prompt_used=prompt_used,
                    file_path=str(video_path),
                    image_url=poster_url,
                    video_url=video_url,
                    colors_used=colors,
                    provider=f"{provider}_video_mp4",
                    status="ready",
                )
                return {"visual_asset": asset.model_dump()}

            common_meta = {
                "width": width,
                "height": height,
                "brand_name": brand_name,
                "title": title,
                "cta": cta,
                "pillar": pillar,
                "colors": colors,
            }

            if provider == "fal":
                file_path = generate_fal_image(prompt_used, tenant_id, aspect_ratio, **common_meta)
            elif provider == "together":
                file_path = generate_together_image(
                    prompt_used,
                    tenant_id,
                    width,
                    height,
                    brand_name=brand_name,
                    title=title,
                    cta=cta,
                    pillar=pillar,
                    colors=colors,
                )
            elif provider == "openai":
                file_path = generate_openai_image(prompt_used, tenant_id, aspect_ratio, **common_meta)
            elif provider == "gemini":
                file_path = generate_gemini_imagen(prompt_used, tenant_id, aspect_ratio, **common_meta)
            elif provider == "pollinations":
                try:
                    file_path = generate_pollinations_image(
                        prompt_used,
                        tenant_id,
                        width,
                        height,
                        brand_name=brand_name,
                        title=title,
                        cta=cta,
                        pillar=pillar,
                        colors=colors,
                    )
                except Exception:
                    file_path = generate_local_branded_image(
                        tenant_id=tenant_id,
                        title=title,
                        hook=hook,
                        cta=cta,
                        pillar=pillar,
                        brand_name=brand_name,
                        colors=colors,
                        platform=platform,
                        aspect_ratio=aspect_ratio,
                        width=width,
                        height=height,
                    )
            else:
                file_path = generate_local_branded_image(
                    tenant_id=tenant_id,
                    title=title,
                    hook=hook,
                    cta=cta,
                    pillar=pillar,
                    brand_name=brand_name,
                    colors=colors,
                    platform=platform,
                    aspect_ratio=aspect_ratio,
                    width=width,
                    height=height,
                )

            rel_url = "/" + str(file_path).replace("\\", "/")
            asset = VisualAsset(
                platform=platform if platform in {"instagram", "facebook"} else "instagram",
                media_type="image",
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
        media_type=media_type,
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
