"""Client Creatomate API v2 pour la generation de videos motion-graphics et visuels de marque."""
import re
import time

import httpx

from app.config import settings

CREATOMATE_API = "https://api.creatomate.com/v2/renders"
CREATOMATE_TEMPLATES_API = "https://api.creatomate.com/v2/templates"


def _creatomate_headers() -> dict[str, str]:
    key = (settings.creatomate_api_key or "").strip()
    if not key:
        raise RuntimeError("CREATOMATE_API_KEY manquant dans .env")
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _build_branded_renderscript(
    *,
    width: int,
    height: int,
    output_format: str,
    brand_name: str,
    title: str,
    hook: str,
    cta: str,
    pillar: str,
    primary_hex: str,
    secondary_hex: str,
    media_source_url: str = "",
) -> dict:
    """Construit un RenderScript Creatomate v2 autonome aux couleurs et textes de la marque."""
    bg_color = "#0f172a"
    accent = primary_hex or "#10b981"
    soft = secondary_hex or "#d1fae5"
    elements: list[dict] = [
        {
            "type": "shape",
            "track": 1,
            "time": "0 s",
            "duration": "6.5 s" if output_format == "mp4" else None,
            "path": "M 0 0 L 100 0 L 100 100 L 0 100 L 0 0 Z",
            "width": "100%",
            "height": "100%",
            "fill_color": bg_color,
        }
    ]
    if media_source_url:
        elements.append({
            "type": "image",
            "track": 2,
            "time": "0 s",
            "source": media_source_url,
            "width": "100%",
            "height": "100%",
            "fit": "cover",
            "animations": [
                {"time": "start", "duration": "6.5 s", "easing": "quadratic-in-out", "type": "scale", "start_scale": "100%", "end_scale": "114%"}
            ] if output_format == "mp4" else [],
        })
    elements.extend([
        {
            "type": "shape",
            "track": 3,
            "time": "0 s",
            "path": "M 0 0 L 100 0 L 100 100 L 0 100 L 0 0 Z",
            "width": "100%",
            "height": "100%",
            "fill_color": [{"offset": "0%", "color": "rgba(8,12,22,0.20)"}, {"offset": "100%", "color": "rgba(8,12,22,0.88)"}],
            "fill_mode": "linear",
        },
        {
            "type": "text",
            "track": 4,
            "time": "0 s",
            "x": "8%",
            "y": "8%",
            "x_anchor": "0%",
            "y_anchor": "0%",
            "width": "84%",
            "text": f"{(brand_name or 'BRAND').upper()}{f'  ·  {pillar.upper()}' if pillar else ''}",
            "font_family": "Montserrat",
            "font_weight": "700",
            "font_size": "3.2 vmin",
            "fill_color": soft,
        },
        {
            "type": "text",
            "track": 5,
            "time": "0.2 s" if output_format == "mp4" else "0 s",
            "x": "8%",
            "y": "68%",
            "x_anchor": "0%",
            "y_anchor": "50%",
            "width": "84%",
            "text": title or brand_name,
            "font_family": "Montserrat",
            "font_weight": "800",
            "font_size": "6.5 vmin",
            "line_height": "115%",
            "fill_color": "#ffffff",
            "shadow_color": "rgba(0,0,0,0.45)",
            "shadow_blur": "2 vmin",
            "animations": [{"time": "start", "duration": "0.8 s", "easing": "quadratic-out", "type": "text-slide", "direction": "up"}] if output_format == "mp4" else [],
        },
        {
            "type": "text",
            "track": 6,
            "time": "0.5 s" if output_format == "mp4" else "0 s",
            "x": "8%",
            "y": "86%",
            "x_anchor": "0%",
            "y_anchor": "50%",
            "width": "84%",
            "text": f"{hook + '  ·  ' if hook else ''}{cta or 'Decouvrir'}",
            "font_family": "Montserrat",
            "font_weight": "700",
            "font_size": "3.6 vmin",
            "fill_color": accent,
            "background_color": "rgba(15,23,42,0.85)",
            "background_x_padding": "22%",
            "background_y_padding": "35%",
            "background_border_radius": "50%",
        },
    ])
    return {
        "output_format": output_format,
        "width": width,
        "height": height,
        "duration": "6.5 s" if output_format == "mp4" else None,
        "elements": elements,
    }


def submit_and_wait_render(payload: dict, poll_timeout: int = 180) -> bytes:
    """Soumet un rendu Creatomate /v2/renders, attend la fin et telecharge les octets."""
    headers = _creatomate_headers()
    resp = httpx.post(CREATOMATE_API, headers=headers, json=payload, timeout=45)
    if resp.status_code >= 400:
        raise RuntimeError(f"Erreur Creatomate ({resp.status_code}) : {resp.text[:300]}")
    data = resp.json()
    render = data[0] if isinstance(data, list) else data
    render_id = render.get("id")
    if not render_id:
        raise RuntimeError("Reponse Creatomate sans id de rendu")

    status = (render.get("status") or "").lower()
    url = render.get("url") or ""
    deadline = time.time() + poll_timeout
    while status not in {"succeeded", "failed"} and time.time() < deadline:
        time.sleep(2.0)
        st = httpx.get(f"{CREATOMATE_API}/{render_id}", headers=headers, timeout=30)
        st.raise_for_status()
        sdata = st.json()
        render = sdata[0] if isinstance(sdata, list) else sdata
        status = (render.get("status") or "").lower()
        url = render.get("url") or url

    if status == "failed":
        raise RuntimeError(f"Rendu Creatomate echoue : {render.get('error_message') or render}")
    if status != "succeeded" or not url:
        raise TimeoutError("Delai d'attente depasse pour le rendu Creatomate")

    dl = httpx.get(url, timeout=90, follow_redirects=True)
    dl.raise_for_status()
    return dl.content


def _collect_element_names(elements: list[dict], out: set[str]) -> None:
    for el in elements or []:
        if el.get("name"):
            out.add(el["name"])
        if el.get("elements"):
            _collect_element_names(el["elements"], out)


def _inspect_template_elements(template_id: str) -> set[str]:
    try:
        r = httpx.get(f"{CREATOMATE_TEMPLATES_API}/{template_id}", headers=_creatomate_headers(), timeout=15)
        if r.status_code == 200:
            els = (r.json().get("source") or {}).get("elements") or []
            names: set[str] = set()
            _collect_element_names(els, names)
            return names
    except Exception:
        pass
    return set()


def _find_public_product_image_url(query: str) -> str:
    """Cherche une URL HTTPS d'image produit propre (sans watermark) via Tavily pour Creatomate."""
    tk = (settings.tavily_api_key or "").strip()
    if not tk or not query.strip():
        return ""
    blocked = ("dreamstime", "shutterstock", "istock", "alamy", "getty", "123rf", "depositphotos", "lookaside")
    try:
        resp = httpx.post(
            "https://api.tavily.com/search",
            json={
                "api_key": tk,
                "query": f"{query[:160]} product photo",
                "include_images": True,
                "max_results": 6,
            },
            timeout=15,
        )
        if resp.status_code >= 400:
            return ""
        for url in resp.json().get("images") or []:
            low = (url or "").lower()
            if not low.startswith("https://") or any(b in low for b in blocked):
                continue
            try:
                chk = httpx.get(url, timeout=8, follow_redirects=True)
                if chk.status_code == 200 and "image" in (chk.headers.get("content-type") or "").lower() and len(chk.content) > 4000:
                    return url
            except Exception:
                continue
    except Exception:
        pass
    return ""


def _extract_price_label(*texts: str, fallback: str = "Edition") -> str:
    combined = " ".join(t for t in texts if t)
    m = re.search(r"(?:[$€£]\s*\d+(?:[.,]\d+)?|\d+(?:[.,]\d+)?\s*(?:€|\$|£|DT|TND|EUR|USD))", combined, re.IGNORECASE)
    if m:
        return m.group(0).strip()
    return fallback[:16]


def render_creatomate_media(
    *,
    output_format: str = "mp4",
    width: int = 1080,
    height: int = 1080,
    brand_name: str = "Brand",
    title: str = "",
    hook: str = "",
    cta: str = "",
    pillar: str = "",
    description: str = "",
    product_name: str = "",
    price_text: str = "",
    logo_url: str = "",
    colors: list[str] | None = None,
    media_source_url: str = "",
    prompt: str = "",
) -> bytes:
    """Genere une video MP4 ou image PNG via le template Creatomate configure (ou RenderScript dynamique)."""
    template_id = (settings.creatomate_template_id or "").strip()
    if output_format == "mp4" and template_id:
        el_names = _inspect_template_elements(template_id)
        top_line = (hook or brand_name or "Decouvrez").strip()[:65]
        hero_line = (product_name or title or brand_name or "Nouvelle edition").strip()[:45]
        sub_line = (cta or "Decouvrir").strip()[:28]
        desc_line = (description or hook or title or "").strip()[:115]
        handle_slug = re.sub(r"[^a-z0-9_]", "", (brand_name or "brand").lower()) or "brand"

        modifications: dict[str, str] = {}
        if "Product-Name" in el_names or "Product-Image" in el_names or "Product-Description" in el_names:
            badge_val = (pillar or "Nouveau").strip()[:16]
            price_val = price_text.strip() or _extract_price_label(title, hook, description, fallback=brand_name or "Nouveau")
            search_q = prompt[:140] if prompt else f"{product_name or title} {brand_name}"
            img_url = media_source_url or _find_public_product_image_url(search_q)

            if "Badge" in el_names:
                modifications["Badge.text"] = badge_val
            if "Product-Name" in el_names:
                modifications["Product-Name.text"] = hero_line
            if "Product-Description" in el_names:
                modifications["Product-Description.text"] = desc_line
            if "Price" in el_names:
                modifications["Price.text"] = price_val
            if "CTA" in el_names:
                modifications["CTA.text"] = sub_line
            if img_url and "Product-Image" in el_names:
                modifications["Product-Image.source"] = img_url
            if "Logo" in el_names:
                if logo_url:
                    modifications["Logo.source"] = logo_url
                else:
                    modifications["Logo.opacity"] = "0%"
        elif "Handle" in el_names or "Clip-1" in el_names:
            modifications["Handle.text"] = f"@{handle_slug}"
            if "Subtitles" in el_names:
                modifications["Subtitles.transcript_source"] = ""
                modifications["Subtitles.text"] = f"{hero_line}\n{sub_line}" if sub_line else hero_line
            if media_source_url and "Clip-1" in el_names:
                modifications["Clip-1.source"] = media_source_url
        else:
            video_src = media_source_url or "https://creatomate.com/files/assets/7347c3b7-e1a8-4439-96f1-f3dfc95c3d28"
            emph = sub_line or brand_name or "Decouvrir"
            modifications["Video.source"] = video_src
            modifications["Text-1.text"] = f"{brand_name.upper()} — {top_line}" if brand_name else top_line
            modifications["Text-2.text"] = f"{hero_line}\n[size 150%]{emph}[/size]"

        payload: dict = {
            "template_id": template_id,
            "modifications": modifications,
        }
        return submit_and_wait_render(payload)

    primary_hex = (colors or ["#10b981"])[0]
    secondary_hex = (colors or ["#10b981", "#d1fae5"])[1] if colors and len(colors) > 1 else "#d1fae5"
    source = _build_branded_renderscript(
        width=width,
        height=height,
        output_format=output_format,
        brand_name=brand_name,
        title=title,
        hook=hook,
        cta=cta,
        pillar=pillar,
        primary_hex=primary_hex,
        secondary_hex=secondary_hex,
        media_source_url=media_source_url,
    )
    return submit_and_wait_render({"source": source})
