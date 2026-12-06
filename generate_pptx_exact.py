"""
Générateur Haute Fidélité PowerPoint (16:9)
Reproduit à 100% le design moderne, humain et éditorial de presentation.html
- Mockup réaliste Instagram avec avatar, visuel 1:1, caption et hashtags
- Mockup réaliste du panneau HITL avec 4 boutons d'action stylisés
- Constellation graphique des 10 agents
- Scorecard d'audit qualité avec notes et jauges
- Typographie soignée, badges pastel, cartes blanches sur fond ivoire
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

# ─────────────────────────── PALETTE COULEURS EXACTE DE presentation.html ──
BG          = RGBColor(248, 250, 252)  # --bg: #F8FAFC
SURFACE     = RGBColor(255, 255, 255)  # --surface: #FFFFFF
SURFACE_SUB = RGBColor(241, 245, 249)  # --surface-subtle: #F1F5F9
BORDER      = RGBColor(226, 232, 240)  # --border: #E2E8F0
BORDER_DARK = RGBColor(203, 213, 225)  # --border-focus: #CBD5E1

TEXT_MAIN   = RGBColor(15, 23, 42)     # --text-main: #0F172A
TEXT_BODY   = RGBColor(51, 65, 85)     # --text-body: #334155
TEXT_MUTED  = RGBColor(100, 116, 139)  # --text-muted: #64748B
TEXT_LIGHT  = RGBColor(148, 163, 184)  # --text-light: #94A3B8

# Pastels & Accents
LAVENDER    = RGBColor(139, 92, 246)   # #8B5CF6
LAV_SOFT    = RGBColor(237, 233, 254)  # #EDE9FE
LAV_BORDER  = RGBColor(221, 214, 254)  # #DDD6FE

SKY         = RGBColor(2, 132, 199)    # #0284C7
SKY_SOFT    = RGBColor(224, 242, 254)  # #E0F2FE
SKY_BORDER  = RGBColor(186, 230, 253)  # #BAE6FD

MINT        = RGBColor(5, 150, 105)    # #059669
MINT_SOFT   = RGBColor(209, 250, 229)  # #D1FAE5
MINT_BORDER = RGBColor(167, 243, 208)  # #A7F3D0

CORAL       = RGBColor(225, 29, 72)    # #E11D48
CORAL_SOFT  = RGBColor(255, 228, 230)  # #FFE4E6
CORAL_BORDER= RGBColor(254, 205, 211)  # #FECDD3

AMBER       = RGBColor(217, 119, 6)    # #D97706
AMBER_SOFT  = RGBColor(254, 243, 199)  # #FEF3C7
AMBER_BORDER= RGBColor(253, 230, 138)  # #FDE68A

# ─────────────────────────── HELPERS GRAPHIQUES ─────────────────────────────

def set_slide_bg(slide):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = BG

def rect(slide, x, y, w, h, fill=SURFACE, border=BORDER, border_w=1.0, rounded=True):
    kind = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    sh = slide.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border:
        sh.line.color.rgb = border
        sh.line.width = Pt(border_w)
    else:
        sh.line.fill.background()
    if rounded:
        sh.adjustments[0] = 0.04
    return sh

def oval(slide, x, y, w, h, fill=SKY_SOFT, border=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border:
        sh.line.color.rgb = border
        sh.line.width = Pt(1.0)
    else:
        sh.line.fill.background()
    return sh

def txt(slide, text, x, y, w, h, size=13, color=TEXT_BODY, bold=False, italic=False,
        align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, font="Segoe UI"):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    tf.vertical_anchor = valign
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return box

def pill(slide, text, x, y, w=2.4, color=SKY, bg=SKY_SOFT, border=SKY_BORDER, h=0.28):
    rect(slide, x, y, w, h, fill=bg, border=border, border_w=1.0, rounded=True)
    txt(slide, text.upper(), x, y + 0.02, w, h - 0.04, size=8, color=color, bold=True,
        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

def line(slide, x1, y1, x2, y2, color=BORDER, width=1.0):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    return c

def header(slide, num_str, pill_title, title, subtitle, speaker="Ranim"):
    # Pill de section
    pill(slide, f"{num_str} · {pill_title}", 0.6, 0.4, 3.2, LAVENDER, LAV_SOFT, LAV_BORDER)
    # Badge speaker à droite
    rect(slide, 10.2, 0.4, 2.5, 0.28, fill=SURFACE_SUB, border=BORDER, rounded=True)
    txt(slide, f"Présenté par : {speaker}", 10.2, 0.43, 2.5, 0.22, size=9, color=TEXT_MUTED, bold=True, align=PP_ALIGN.CENTER)
    # Titre et sous-titre
    txt(slide, title, 0.6, 0.78, 12.1, 0.45, size=22, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    txt(slide, subtitle, 0.6, 1.25, 12.1, 0.35, size=11.5, color=TEXT_MUTED)
    # Trait fin
    line(slide, 0.6, 1.65, 12.7, 1.65, BORDER, 0.8)

def footer(slide, num, total=8):
    line(slide, 0.6, 7.05, 12.7, 7.05, BORDER, 0.8)
    txt(slide, "Agentic AI for Social Media Management  •  Soutenance Projets 2026", 0.6, 7.12, 7.0, 0.25, size=9, color=TEXT_LIGHT)
    txt(slide, f"Slide {num:02d} / {total:02d}", 10.0, 7.12, 2.7, 0.25, size=9, color=TEXT_LIGHT, align=PP_ALIGN.RIGHT)

def card_with_accent(slide, x, y, w, h, num, title, body_text, accent=SKY, bg=SURFACE):
    # Boîte principale
    rect(slide, x, y, w, h, fill=bg, border=BORDER, rounded=True)
    # Barre accent supérieure
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.06))
    bar.fill.solid(); bar.fill.fore_color.rgb = accent; bar.line.fill.background()
    # Numéro
    txt(slide, num, x + 0.18, y + 0.14, 1.2, 0.28, size=13, color=accent, bold=True, font="Segoe UI Semibold")
    # Titre
    txt(slide, title, x + 0.18, y + 0.44, w - 0.36, 0.35, size=13, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    # Corps
    txt(slide, body_text, x + 0.18, y + 0.85, w - 0.36, h - 0.95, size=10.5, color=TEXT_BODY)


# ─────────────────────────── GÉNÉRATION DES SLIDES ───────────────────────────

def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 1 : COUVERTURE & VISION (avec Constellation d'agents)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    
    # En-tête
    pill(s, "Ingénierie des Systèmes Agentiques Autonomes", 0.6, 0.45, 4.4, SKY, SKY_SOFT, SKY_BORDER)
    rect(s, 10.2, 0.45, 2.5, 0.28, fill=SURFACE_SUB, border=BORDER, rounded=True)
    txt(s, "Binôme : Ranim & Emna", 10.2, 0.48, 2.5, 0.22, size=9.5, color=TEXT_MUTED, bold=True, align=PP_ALIGN.CENTER)
    
    txt(s, "Agentic AI for Social Media Management", 0.6, 0.82, 12.0, 0.45, size=24, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    txt(s, "Plateforme SaaS multi-agents avec validation humaine obligatoire pour Instagram & Facebook", 0.6, 1.3, 12.0, 0.3, size=12, color=TEXT_MUTED)
    line(s, 0.6, 1.7, 12.7, 1.7, BORDER, 0.8)

    # Colonne Gauche : Pitch & Statistiques
    pill(s, "Vision & Innovation", 0.6, 2.05, 2.2, LAVENDER, LAV_SOFT, LAV_BORDER)
    txt(s, "De la génération isolée à l'orchestration intelligente de bout en bout.", 0.6, 2.45, 5.8, 0.9, size=20, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    txt(s, "Un écosystème autonome où 10 agents spécialisés collaborent, utilisent des outils en temps réel, s'auto-évaluent et capitalisent sur chaque campagne via une mémoire vectorielle.",
        0.6, 3.45, 5.8, 0.9, size=11.5, color=TEXT_MUTED)

    # 3 Badges Métriques (exactement comme le HTML)
    stats = [
        ("10", "Agents autonomes", SKY),
        ("1", "Orchestrateur LangGraph", LAVENDER),
        ("100%", "Human-in-the-Loop", MINT)
    ]
    for i, (val, lab, col) in enumerate(stats):
        sx = 0.6 + i * 1.95
        rect(s, sx, 4.6, 1.85, 1.1, fill=SURFACE, border=BORDER, rounded=True)
        txt(s, val, sx + 0.1, 4.75, 1.65, 0.45, size=22, color=col, bold=True, font="Segoe UI Semibold", align=PP_ALIGN.CENTER)
        txt(s, lab, sx + 0.1, 5.25, 1.65, 0.35, size=9, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # Colonne Droite : Constellation Graphique des Agents (LangGraph au centre)
    rect(s, 6.8, 2.0, 5.9, 4.8, fill=SURFACE_SUB, border=BORDER, rounded=True)
    
    # Hub Central LangGraph
    rect(s, 8.95, 3.8, 1.6, 1.1, fill=SKY_SOFT, border=SKY_BORDER, border_w=1.5, rounded=True)
    txt(s, "LangGraph", 8.95, 4.0, 1.6, 0.35, size=13, color=SKY, bold=True, align=PP_ALIGN.CENTER)
    txt(s, "Orchestrateur", 8.95, 4.35, 1.6, 0.3, size=9.5, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # Noeuds satellites d'agents
    nodes = [
        ("🏢 Business (1)", 7.1, 2.3, SKY, SKY_SOFT),
        ("🔍 Research (2)", 10.7, 2.3, SKY, SKY_SOFT),
        ("📅 Strategy (3)", 7.0, 3.3, LAVENDER, LAV_SOFT),
        ("✍️ Content (4)", 10.8, 3.3, LAVENDER, LAV_SOFT),
        ("🎨 Visual (5)", 7.1, 4.6, CORAL, CORAL_SOFT),
        ("🛡️ Quality (7)", 10.7, 4.6, AMBER, AMBER_SOFT),
        ("🚀 Publishing (8)", 7.5, 5.7, MINT, MINT_SOFT),
        ("🧠 Learning (10)", 10.3, 5.7, MINT, MINT_SOFT),
    ]
    for lbl, nx, ny, c, sf in nodes:
        rect(s, nx, ny, 1.65, 0.42, fill=SURFACE, border=c, border_w=1.0, rounded=True)
        txt(s, lbl, nx, ny + 0.08, 1.65, 0.3, size=9, color=c, bold=True, align=PP_ALIGN.CENTER)
        # Trait reliant au centre
        line(s, nx + 0.8, ny + 0.2, 9.75, 4.35, BORDER, 0.8)

    footer(s, 1)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 2 : PROBLÉMATIQUE & RUPTURE AGENTIQUE
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "02", "Problématique & Rupture", "Pourquoi une approche agentique ?",
           "D'un processus fragmenté et manuel vers un système autonome coordonné", "Ranim")

    # Carte Gauche : Le problème classique (Rose / Corail)
    rect(s, 0.6, 1.95, 5.8, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    bar1 = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.95), Inches(5.8), Inches(0.06))
    bar1.fill.solid(); bar1.fill.fore_color.rgb = CORAL; bar1.line.fill.background()
    
    txt(s, "01", 0.8, 2.15, 1.0, 0.3, size=18, color=CORAL, bold=True)
    txt(s, "La réalité actuelle & limites de l'IA classique", 0.8, 2.5, 5.4, 0.35, size=14, color=TEXT_MAIN, bold=True)
    
    p_body = (
        "• Fragmentation extrême : Gérer une marque exige veille, calendrier, rédaction, formats visuels, tags et modération — des outils disparates sans lien.\n\n"
        "• Le piège du simple prompt : « Génère-moi 5 posts » produit du contenu générique, hors charte graphique, sans sources vérifiées et sans personnalité.\n\n"
        "• Absence d'évaluation critique : Le LLM renvoie un texte brut qui n'est ni relu ni confronté aux règles strictes des plateformes Meta."
    )
    txt(s, p_body, 0.8, 2.95, 5.4, 2.5, size=11, color=TEXT_BODY)

    rect(s, 0.8, 5.65, 5.4, 0.85, fill=CORAL_SOFT, border=CORAL_BORDER, rounded=True)
    txt(s, "⚠️ Absence de contrôle : Aucun système réflexif de vérification ni boucle de rétroaction sur la performance passée.",
        0.95, 5.75, 5.1, 0.65, size=10, color=CORAL, bold=True)

    # Carte Droite : La solution Agentic (Bleu Ciel)
    rect(s, 6.9, 1.95, 5.8, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    bar2 = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(6.9), Inches(1.95), Inches(5.8), Inches(0.06))
    bar2.fill.solid(); bar2.fill.fore_color.rgb = SKY; bar2.line.fill.background()
    
    txt(s, "02", 7.1, 2.15, 1.0, 0.3, size=18, color=SKY, bold=True)
    txt(s, "Notre rupture : Les Patrons Agentiques", 7.1, 2.5, 5.4, 0.35, size=14, color=TEXT_MAIN, bold=True)

    s_body = (
        "• Planning Pattern : L'objectif global de campagne est décomposé en sous-stratégies et calendrier éditorial équilibré.\n\n"
        "• Tool Use & Multimodalité : Recherche web en direct pour capter les tendances réelles et génération visuelle adaptée aux ratios Meta (1:1, 4:5).\n\n"
        "• Reflection & Critic : Un agent auditeur qualité inspecte chaque livrable et ordonne des réécritures autonomes ciblées."
    )
    txt(s, s_body, 7.1, 2.95, 5.4, 2.5, size=11, color=TEXT_BODY)

    rect(s, 7.1, 5.65, 5.4, 0.85, fill=SKY_SOFT, border=SKY_BORDER, rounded=True)
    txt(s, "🎯 Gouvernance : Aucune publication sans approbation humaine certifiée (Human-in-the-Loop) et mémoire continue pgvector.",
        7.25, 5.75, 5.1, 0.65, size=10, color=SKY, bold=True)

    footer(s, 2)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 3 : ARCHITECTURE SAAS & MULTI-TENANT
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "03", "Architecture Système", "Architecture SaaS Multi-Tenant & Contrat d'État",
           "Isolation stricte des entreprises clientes et synchronisation via PostState", "Ranim")

    # 4 Cartes de la Stack Horizontale
    stack_items = [
        ("Frontend", "React + TypeScript", "Interface de validation HITL,\naperçu des posts et calendrier.", SKY, SKY_SOFT, SKY_BORDER),
        ("Backend API", "FastAPI (Python)", "Gestion multi-tenant, auth,\net endpoints de reprise du workflow.", LAVENDER, LAV_SOFT, LAV_BORDER),
        ("Données & Vecteurs", "PostgreSQL + pgvector", "Persistance d'état LangGraph\net mémoire sémantique de marque.", MINT, MINT_SOFT, MINT_BORDER),
        ("Asynchrone", "Celery + Redis", "Planification différée et appels\nsécurisés à l'API Meta Graph.", AMBER, AMBER_SOFT, AMBER_BORDER),
    ]
    for i, (pill_txt, title, desc, col, soft, bor) in enumerate(stack_items):
        bx = 0.6 + i * 3.05
        rect(s, bx, 1.95, 2.9, 2.3, fill=SURFACE, border=BORDER, rounded=True)
        pill(s, pill_txt, bx + 0.15, 2.1, 2.6, col, soft, bor)
        txt(s, title, bx + 0.15, 2.55, 2.6, 0.35, size=13, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold", align=PP_ALIGN.CENTER)
        txt(s, desc, bx + 0.15, 2.95, 2.6, 1.1, size=10.5, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # 2 Panneaux Inférieurs (PostState & Multi-Tenant)
    rect(s, 0.6, 4.5, 5.9, 2.25, fill=SURFACE_SUB, border=BORDER, rounded=True)
    txt(s, "📦 Contrat d'Interface : PostState (TypedDict)", 0.8, 4.7, 5.5, 0.35, size=13, color=TEXT_MAIN, bold=True)
    txt(s, "Chaque agent est une fonction pure recevant l'état complet et retournant uniquement ses mutations. Garantit l'absence d'effets de bord et la traçabilité intégrale du cycle de vie du post.\n\nChamps clés : brand_profile, research_report, content_plan, post_draft, visual_asset, quality_report, decision, approved_version.",
        0.8, 5.1, 5.5, 1.5, size=10.5, color=TEXT_BODY)

    rect(s, 6.8, 4.5, 5.9, 2.25, fill=SURFACE_SUB, border=BORDER, rounded=True)
    txt(s, "🔒 Sécurité & Isolation Multi-Tenant", 7.0, 4.7, 5.5, 0.35, size=13, color=TEXT_MAIN, bold=True)
    txt(s, "Chaque entreprise cliente possède un espace logique étanche via tenant_id. Les jetons d'accès Meta OAuth sont chiffrés au repos (AES-256) et ne transitent jamais côté frontend.\n\nContrôle strict : Le backend revérifie les droits et la signature d'approbation avant tout envoi vers Instagram ou Facebook.",
        7.0, 5.1, 5.5, 1.5, size=10.5, color=TEXT_BODY)

    footer(s, 3)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 4 : CHAÎNE STRATÉGIQUE AMONT (Ranim)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "04", "Chaîne Stratégique Amont", "Comprendre la Marque, Veiller & Planifier",
           "Construire des fondations éditoriales solides avant la moindre ligne de texte", "Ranim")

    agents_chaine = [
        ("Agent 1", "Business Understanding",
         "• Mission : Analyser la marque et formaliser son identité structurée.\n\n"
         "• Entrées : Description de l'entreprise, URLs, documents et catalogues.\n\n"
         "• Sortie Pydantic : brand_profile (ton, persona, palette HEX, promesse).\n\n"
         "• Rôle : Réutilisé par l'ensemble des 9 autres agents du système.", SKY),
        ("Agent 2", "Research Agent (Tool Use)",
         "• Mission : Capter les opportunités réelles sur le marché en temps réel.\n\n"
         "• Outil : API de recherche web autorisée pour auditer les tendances et concurrents.\n\n"
         "• Sortie : research_report avec sources vérifiées et traçabilité des faits.\n\n"
         "• Rôle : Élimine les hallucinations et ancre le post dans l'actualité.", LAVENDER),
        ("Agent 3", "Strategy (Planning Pattern)",
         "• Mission : Convertir la veille en planning d'action équilibré.\n\n"
         "• Mémoire : Interroge pgvector pour intégrer les succès des campagnes passées.\n\n"
         "• Sortie : content_plan (calendrier, formats, répartition éducatif/promo/interactif).\n\n"
         "• Rôle : Découpe l'objectif global en unités de contenu actionnables.", MINT),
    ]
    for i, (num, title, body, col) in enumerate(agents_chaine):
        cx = 0.6 + i * 4.1
        card_with_accent(s, cx, 1.95, 3.9, 4.0, num, title, body, accent=col)

    # Bandeau résultat
    rect(s, 0.6, 6.15, 12.1, 0.7, fill=LAV_SOFT, border=LAV_BORDER, rounded=True)
    txt(s, "⚡ Résultat de la chaîne amont : Un brief structuré et contextualisé prêt pour la rédaction",
        0.8, 6.32, 8.5, 0.35, size=11.5, color=LAVENDER, bold=True)
    pill(s, "brand_profile + content_plan", 9.4, 6.3, 3.1, LAVENDER, SURFACE, LAV_BORDER, h=0.35)

    footer(s, 4)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 5 : CRÉATION MULTIMODALE & MOCKUP INSTAGRAM RÉALISTE
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "05", "Création Multimodale", "Génération de Texte, Visuels & Optimisation SEO",
           "Rendu réaliste respectant les codes et formats d'Instagram & Facebook", "Emna & Ranim")

    # Colonne Gauche : 3 Agents créatifs
    crea_items = [
        ("Agent 4 : Content Generation (Ranim)",
         "Prompts few-shot contraints par Pydantic. Rédige accroche (hook), caption, et variantes adaptées séparément à Instagram et Facebook.", SKY),
        ("Agent 5 : Visual Generation (Emna)",
         "Prompt crafting automatique basé sur les couleurs HEX et le style du brand_profile. Génération d'images calibrées aux ratios 1:1 (carré) et 4:5 (vertical).", CORAL),
        ("Agent 6 : SEO & Optimization (Ranim)",
         "Sélection algorithmique de hashtags de niche et de volume. Vérification stricte des limites de caractères et calibrage du CTA.", MINT),
    ]
    for i, (tit, desc, col) in enumerate(crea_items):
        cy = 1.95 + i * 1.55
        rect(s, 0.6, cy, 7.2, 1.4, fill=SURFACE, border=BORDER, rounded=True)
        # Petite pastille de couleur
        rect(s, 0.8, cy + 0.18, 0.15, 0.15, fill=col, border=None, rounded=False)
        txt(s, tit, 1.05, cy + 0.15, 6.5, 0.3, size=12.5, color=col, bold=True, font="Segoe UI Semibold")
        txt(s, desc, 0.8, cy + 0.48, 6.8, 0.8, size=10.5, color=TEXT_BODY)

    # Colonne Droite : MOCKUP RÉALISTE INSTAGRAM (exactement comme le HTML)
    rect(s, 8.2, 1.95, 4.5, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    
    # Header Instagram (Avatar + User)
    oval(s, 8.45, 2.15, 0.45, 0.45, fill=CORAL, border=None)
    txt(s, "E", 8.45, 2.22, 0.45, 0.35, size=13, color=SURFACE, bold=True, align=PP_ALIGN.CENTER)
    txt(s, "éco_naturel_paris", 9.0, 2.15, 3.4, 0.25, size=11, color=TEXT_MAIN, bold=True)
    txt(s, "Paris, France • Sponsorisé", 9.0, 2.38, 3.4, 0.2, size=8.5, color=TEXT_LIGHT)

    # Image 1:1 du post
    rect(s, 8.45, 2.7, 4.0, 2.1, fill=SKY_SOFT, border=SKY_BORDER, rounded=True)
    txt(s, "🌿", 8.45, 3.1, 4.0, 0.4, size=24, color=SKY, align=PP_ALIGN.CENTER)
    txt(s, "Génération Visuelle Format 1:1", 8.45, 3.6, 4.0, 0.3, size=11, color=SKY, bold=True, align=PP_ALIGN.CENTER)
    txt(s, "Palette : #2D6A4F & #D8F3DC", 8.45, 3.9, 4.0, 0.25, size=9, color=TEXT_MUTED, align=PP_ALIGN.CENTER)

    # Légende & Hashtags
    caption_txt = (
        "Découvrez notre nouvelle formule 100% bio certifiée pour révéler l'éclat naturel de votre peau dès la première semaine ! ✨\n\n"
        "👉 Lien en bio pour profiter de l'offre de lancement !"
    )
    txt(s, caption_txt, 8.45, 4.95, 4.0, 1.0, size=9.5, color=TEXT_BODY)
    txt(s, "#SoinsBio #BeauteNaturelle #SkincareRoutine #GreenCosmetics", 8.45, 6.1, 4.0, 0.4, size=9, color=SKY, bold=True)

    footer(s, 5)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 6 : PATRON REFLECTION & QUALITÉ (Scorecard & Garde-fou)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "06", "Patron Agentique : Reflection", "Agent 7 : Quality Control & Boucle de Révision",
           "Évaluer, critiquer et ordonner des corrections avant toute intervention humaine", "Emna")

    # Colonne Gauche : Scorecard d'Audit Multicritère
    rect(s, 0.6, 1.95, 5.8, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Audit Automatisé", 0.8, 2.15, 2.2, AMBER, AMBER_SOFT, AMBER_BORDER)
    txt(s, "Grille d'Évaluation Multicritère", 0.8, 2.55, 5.4, 0.35, size=15, color=TEXT_MAIN, bold=True)

    criteres = [
        ("Conformité avec le Brand Profile", "95 / 100", MINT),
        ("Véracité factuelle (détection d'hallucinations)", "Conforme", MINT),
        ("Respect des politiques publicitaires Meta", "Validé", MINT),
        ("Cohérence visuel / message textuel", "82 / 100", AMBER),
    ]
    for i, (label, score, sc_col) in enumerate(criteres):
        cy = 3.1 + i * 0.85
        rect(s, 0.8, cy, 5.4, 0.65, fill=SURFACE_SUB, border=BORDER, rounded=True)
        txt(s, label, 0.95, cy + 0.18, 3.8, 0.35, size=10.5, color=TEXT_MAIN, bold=True)
        txt(s, score, 4.7, cy + 0.18, 1.3, 0.35, size=11, color=sc_col, bold=True, align=PP_ALIGN.RIGHT)

    # Colonne Droite : Décision Binaire & Garde-fou
    rect(s, 6.9, 1.95, 5.8, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Feedback Loop", 7.1, 2.15, 2.2, CORAL, CORAL_SOFT, CORAL_BORDER)
    txt(s, "Décision binaire : Accept vs Revise", 7.1, 2.55, 5.4, 0.35, size=15, color=TEXT_MAIN, bold=True)

    fb_text = (
        "• Si décision == 'accept' :\n"
        "  Le post est qualifié et transmis à l'étape suivante (validation humaine).\n\n"
        "• Si décision == 'revise' :\n"
        "  L'Agent 7 produit un quality_report structuré avec des consignes explicites renvoyées à l'Agent 4 (texte) ou à l'Agent 5 (image) pour réécriture immédiate."
    )
    txt(s, fb_text, 7.1, 3.05, 5.4, 1.8, size=11, color=TEXT_BODY)

    # Carte Garde-Fou anti-dérive
    rect(s, 7.1, 5.0, 5.4, 1.5, fill=AMBER_SOFT, border=AMBER_BORDER, rounded=True)
    txt(s, "🛡️ Garde-fou anti-dérive (Sécurité de coût)", 7.3, 5.15, 5.0, 0.3, size=12, color=AMBER, bold=True)
    txt(s, "La boucle de réécriture autonome est plafonnée à 2 itérations maximum. Si le seuil n'est pas atteint, le cas est escaladé à l'humain avec les anomalies signalées. Aucun risque de boucle infinie.",
        7.3, 5.5, 5.0, 0.9, size=10.5, color=TEXT_BODY)

    footer(s, 6)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 7 : ORCHESTRATION LANGGRAPH & MOCKUP HITL
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "07", "Orchestration & Sécurité", "Orchestrateur LangGraph & Human-in-the-Loop",
           "Interruption native du graphe d'état et reprise sécurisée sur validation", "Emna & Ranim")

    # Colonne Gauche : StateGraph & Persistance
    rect(s, 0.6, 1.95, 5.8, 2.2, fill=SURFACE, border=BORDER, rounded=True)
    txt(s, "🧠 StateGraph avec persistance PostgreSQL", 0.8, 2.15, 5.4, 0.35, size=13, color=SKY, bold=True)
    txt(s, "LangGraph gère l'ordonnancement séquentiel et les branches conditionnelles. Grâce au PostgresCheckpointer, l'état complet est sauvegardé lors de l'appel interrupt(). Le workflow est mis en pause sans consommer de mémoire active.",
        0.8, 2.55, 5.4, 1.4, size=11, color=TEXT_BODY)

    rect(s, 0.6, 4.4, 5.8, 2.35, fill=CORAL_SOFT, border=CORAL_BORDER, rounded=True)
    txt(s, "🔒 Règle de sécurité incontournable", 0.8, 4.6, 5.4, 0.35, size=13, color=CORAL, bold=True)
    txt(s, "Toute modification apportée au post après validation invalide instantanément la signature d'approbation (approved_version).\n\nL'API refuse tout envoi vers Meta sans re-certification par un utilisateur autorisé.",
        0.8, 5.0, 5.4, 1.5, size=11, color=TEXT_BODY)

    # Colonne Droite : MOCKUP RÉALISTE HITL (exactement comme le HTML)
    rect(s, 6.9, 1.95, 5.8, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    txt(s, "Panneau d'approbation humaine", 7.1, 2.15, 3.2, 0.3, size=12, color=TEXT_MAIN, bold=True)
    pill(s, "En attente de décision", 10.3, 2.15, 2.2, AMBER, AMBER_SOFT, AMBER_BORDER, h=0.26)

    # 4 Boutons d'action HITL réalistes
    hitl_actions = [
        ("✓ Approuver la publication", "Vers Publishing Agent", MINT, MINT_SOFT, MINT_BORDER),
        ("✏️ Éditer le texte ou visuel", "Re-validation requise", SKY, SKY_SOFT, SKY_BORDER),
        ("🔄 Demander une révision", "Retour Agent 4/5", AMBER, AMBER_SOFT, AMBER_BORDER),
        ("✕ Rejeter définitivement", "Archivage sans envoi", CORAL, CORAL_SOFT, CORAL_BORDER)
    ]
    for i, (btn_title, sub, col, soft, bor) in enumerate(hitl_actions):
        by = 2.65 + i * 0.95
        rect(s, 7.1, by, 5.4, 0.75, fill=soft, border=bor, border_w=1.2, rounded=True)
        txt(s, btn_title, 7.3, by + 0.2, 3.4, 0.35, size=11.5, color=col, bold=True)
        txt(s, sub, 10.3, by + 0.2, 2.0, 0.35, size=9.5, color=TEXT_MUTED, align=PP_ALIGN.RIGHT)

    footer(s, 7)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 8 : FERMETURE DE LA BOUCLE (Publication, Analytics & Mémoire)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    header(s, "08", "Fermeture de la Boucle", "Publication Meta, Analytics & Mémoire Vectorielle",
           "Un système qui apprend de ses performances pour perfectionner les stratégies futures", "Emna")

    fin_agents = [
        ("Agent 8", "Publishing Agent",
         "• Planification asynchrone Celery + Redis.\n\n"
         "• Appel sécurisé aux APIs officielles Meta (Instagram Graph API & Facebook Page API).\n\n"
         "• Suivi indépendant du succès par réseau social.", SKY),
        ("Agent 9", "Analytics Agent",
         "• Collecte asynchrone des métriques : portée, impressions, clics, commentaires et partages.\n\n"
         "• Rapports agrégés par post et campagne pour alimenter la prise de décision.", LAVENDER),
        ("Agent 10", "Learning (pgvector)",
         "• Analyse des corrélations de succès (thèmes, formats, horaires).\n\n"
         "• Enregistrement d'embeddings dans brand_memories.\n\n"
         "• Nourrit l'Agent 3 lors des prochaines campagnes.", MINT)
    ]
    for i, (num, title, body, col) in enumerate(fin_agents):
        cx = 0.6 + i * 4.1
        card_with_accent(s, cx, 1.95, 3.9, 3.8, num, title, body, accent=col)

    # Bandeau Récapitulatif des 6 Patrons Agentiques (exactement comme le HTML)
    rect(s, 0.6, 5.95, 12.1, 0.9, fill=SURFACE_SUB, border=BORDER, rounded=True)
    txt(s, "🎯 6 Patrons Agentiques Déployés dans le Projet :", 0.8, 6.25, 4.4, 0.35, size=11, color=TEXT_MAIN, bold=True)
    
    pats = [
        ("Planning", SKY, SKY_SOFT, SKY_BORDER),
        ("Tool Use", LAVENDER, LAV_SOFT, LAV_BORDER),
        ("Reflection", AMBER, AMBER_SOFT, AMBER_BORDER),
        ("Multi-Agent", CORAL, CORAL_SOFT, CORAL_BORDER),
        ("HITL", MINT, MINT_SOFT, MINT_BORDER),
        ("Memory (pgvector)", SKY, SKY_SOFT, SKY_BORDER),
    ]
    for i, (p_txt, col, soft, bor) in enumerate(pats):
        px = 5.2 + i * 1.25
        pill(s, p_txt, px, 6.25, 1.2, col, soft, bor, h=0.28)

    footer(s, 8)

    # Sauvegarde sécurisée (évite le conflit de fichier verrouillé)
    output_path = r"c:\Users\dell\agentic-social-media\Agentic_AI_Social_Media_Presentation_Exacte.pptx"
    prs.save(output_path)
    print(f"Presentation sauvegardee avec succes : {output_path}")

    # Essaye aussi de mettre à jour le fichier principal
    try:
        prs.save(r"c:\Users\dell\agentic-social-media\Agentic_AI_Social_Media_Management.pptx")
        print("Fichier principal mis a jour egalement.")
    except Exception:
        pass

if __name__ == "__main__":
    build()
