"""Regles et limites deterministes par plateforme sociale (Instagram, Facebook)."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PlatformSpec:
    name: str
    max_title_chars: int
    max_caption_chars: int
    recommended_caption_chars: tuple[int, int]
    max_hashtags: int
    recommended_hashtags: tuple[int, int]
    supported_formats: tuple[str, ...]
    supports_clickable_caption_links: bool
    cta_guidance: str


PLATFORM_LIMITS: dict[str, PlatformSpec] = {
    "instagram": PlatformSpec(
        name="instagram",
        max_title_chars=120,
        max_caption_chars=2200,
        recommended_caption_chars=(120, 500),
        max_hashtags=30,
        recommended_hashtags=(3, 10),
        supported_formats=("image", "carrousel", "reel", "story"),
        supports_clickable_caption_links=False,
        cta_guidance=(
            "Les liens dans la legende ne sont pas cliquables sur Instagram : "
            "privilegier 'lien en bio', 'enregistre ce post', 'commente...' ou 'envoie-nous un DM'."
        ),
    ),
    "facebook": PlatformSpec(
        name="facebook",
        max_title_chars=150,
        max_caption_chars=63206,
        recommended_caption_chars=(80, 400),
        max_hashtags=10,
        recommended_hashtags=(1, 5),
        supported_formats=("image", "carrousel", "reel", "video", "texte", "lien"),
        supports_clickable_caption_links=True,
        cta_guidance=(
            "Facebook supporte les liens cliquables et le partage : "
            "encourager le clic, les commentaires ou le partage."
        ),
    ),
}


def get_platform_spec(platform: str) -> PlatformSpec:
    """Retourne les contraintes pour une plateforme (defaut : instagram si inconnue)."""
    key = (platform or "").strip().lower()
    if key in PLATFORM_LIMITS:
        return PLATFORM_LIMITS[key]
    raise ValueError(
        f"Plateforme non supportee : '{platform}'. Valeurs attendues : {list(PLATFORM_LIMITS)}"
    )


def normalize_hashtags(hashtags: list[str], max_count: int) -> list[str]:
    """Nettoie, prefixe avec '#', deduplique (insensible a la casse) et borne les hashtags."""
    cleaned: list[str] = []
    seen: set[str] = set()
    for raw in hashtags or []:
        tag = (raw or "").strip().replace(" ", "")
        if not tag:
            continue
        if not tag.startswith("#"):
            tag = f"#{tag}"
        if len(tag) <= 1:
            continue
        lowered = tag.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        cleaned.append(tag)
        if len(cleaned) >= max_count:
            break
    return cleaned


def truncate_text(text: str, max_chars: int) -> str:
    """Tronque proprement un texte a max_chars caracteres."""
    value = (text or "").strip()
    if len(value) <= max_chars:
        return value
    if max_chars <= 3:
        return value[:max_chars]
    return value[: max_chars - 3].rstrip() + "..."


def enforce_platform_limits(
    platform: str,
    title: str,
    caption: str,
    cta: str,
    hashtags: list[str],
    prefer_recommended_hashtags: bool = False,
) -> dict:
    """Applique de facon deterministe les limites de la plateforme sur un brouillon."""
    spec = get_platform_spec(platform)
    max_tags = spec.recommended_hashtags[1] if prefer_recommended_hashtags else spec.max_hashtags
    return {
        "platform": spec.name,
        "title": truncate_text(title, spec.max_title_chars),
        "caption": truncate_text(caption, spec.max_caption_chars),
        "cta": truncate_text(cta, 300),
        "hashtags": normalize_hashtags(hashtags, max_tags),
    }
