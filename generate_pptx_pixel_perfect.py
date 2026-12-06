"""
Générateur PowerPoint Pixel-Perfect : Copie conforme de presentation.html
Reprend l'intégralité du style HTML :
- Barre de progression supérieure (gradient/accent fin)
- Bordures fines Slate-200 (#E2E8F0) sur toutes les cartes
- Bordures d'accent supérieures colorées (3px)
- Badges Pill avec fond pastel, bordure pastel et texte coloré
- Formatage typographique riche (Titres en gras, sous-textes en Slate-500)
- Mockup complet et détaillé Instagram (avatar, username, image 1:1, icônes, caption, hashtags)
- Mockup complet HITL (4 boutons d'action avec sous-labels)
- Constellation graphique avec hub central et satellites reliés
- Tableau d'audit qualité avec statuts et notes colorées
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

# ─────────────────────────── PALETTE COULEURS EXACTE DU CSS ────────────────
BG          = RGBColor(248, 250, 252)  # #F8FAFC
SURFACE     = RGBColor(255, 255, 255)  # #FFFFFF
SURFACE_SUB = RGBColor(241, 245, 249)  # #F1F5F9
BORDER      = RGBColor(226, 232, 240)  # #E2E8F0
BORDER_DARK = RGBColor(203, 213, 225)  # #CBD5E1

TEXT_MAIN   = RGBColor(15, 23, 42)     # #0F172A
TEXT_BODY   = RGBColor(51, 65, 85)     # #334155
TEXT_MUTED  = RGBColor(100, 116, 139)  # #64748B
TEXT_LIGHT  = RGBColor(148, 163, 184)  # #94A3B8

# Accents pastel & vifs
SKY         = RGBColor(2, 132, 199)    # #0284C7
SKY_SOFT    = RGBColor(224, 242, 254)  # #E0F2FE
SKY_BORDER  = RGBColor(186, 230, 253)  # #BAE6FD

LAVENDER    = RGBColor(139, 92, 246)   # #8B5CF6
LAV_SOFT    = RGBColor(237, 233, 254)  # #EDE9FE
LAV_BORDER  = RGBColor(221, 214, 254)  # #DDD6FE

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

def draw_top_progress_bar(slide, current_slide, total_slides=8):
    """Barre de progression supérieure comme en HTML."""
    # Fond gris très clair
    bg_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.06))
    bg_bar.fill.solid(); bg_bar.fill.fore_color.rgb = BORDER; bg_bar.line.fill.background()
    # Barre active colorée
    active_w = (13.333 * current_slide) / total_slides
    act_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(active_w), Inches(0.06))
    act_bar.fill.solid(); act_bar.fill.fore_color.rgb = SKY; act_bar.line.fill.background()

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
        sh.adjustments[0] = 0.03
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

def line(slide, x1, y1, x2, y2, color=BORDER, width=1.0):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    return c

def pill(slide, text, x, y, w=2.4, color=SKY, bg=SKY_SOFT, border=SKY_BORDER, h=0.28):
    rect(slide, x, y, w, h, fill=bg, border=border, border_w=1.0, rounded=True)
    box = slide.shapes.add_textbox(Inches(x), Inches(y + 0.01), Inches(w), Inches(h - 0.02))
    tf = box.text_frame
    tf.clear(); tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = text.upper()
    r.font.name = "Segoe UI"
    r.font.size = Pt(8)
    r.font.bold = True
    r.font.color.rgb = color

def header(slide, num_str, pill_title, title, subtitle, speaker="Ranim"):
    # Pill de section
    pill(slide, f"{num_str} · {pill_title}", 0.7, 0.45, 3.2, LAVENDER, LAV_SOFT, LAV_BORDER)
    # Badge speaker à droite
    rect(slide, 10.1, 0.45, 2.5, 0.28, fill=SURFACE_SUB, border=BORDER, rounded=True)
    box = slide.shapes.add_textbox(Inches(10.1), Inches(0.48), Inches(2.5), Inches(0.22))
    tf = box.text_frame; tf.clear(); tf.word_wrap = False
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = f"Présenté par : {speaker}"
    r.font.name = "Segoe UI"; r.font.size = Pt(9); r.font.bold = True; r.font.color.rgb = TEXT_MUTED

    # Titre et sous-titre
    box = slide.shapes.add_textbox(Inches(0.7), Inches(0.82), Inches(11.9), Inches(0.45))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = title
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(22); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    box = slide.shapes.add_textbox(Inches(0.7), Inches(1.3), Inches(11.9), Inches(0.3))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = subtitle
    r.font.name = "Segoe UI"; r.font.size = Pt(11.5); r.font.color.rgb = TEXT_MUTED

    # Trait séparateur
    line(slide, 0.7, 1.7, 12.6, 1.7, BORDER, 0.8)

def footer(slide, num, total=8):
    line(slide, 0.7, 7.05, 12.6, 7.05, BORDER, 0.8)
    box = slide.shapes.add_textbox(Inches(0.7), Inches(7.12), Inches(7.0), Inches(0.25))
    tf = box.text_frame; tf.clear()
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Agentic AI for Social Media Management  •  Soutenance Projets 2026"
    r.font.name = "Segoe UI"; r.font.size = Pt(9); r.font.color.rgb = TEXT_LIGHT

    box = slide.shapes.add_textbox(Inches(9.9), Inches(7.12), Inches(2.7), Inches(0.25))
    tf = box.text_frame; tf.clear()
    p = tf.paragraphs[0]; p.alignment = PP_ALIGN.RIGHT
    r = p.add_run(); r.text = f"Slide {num:02d} / {total:02d}"
    r.font.name = "Segoe UI"; r.font.size = Pt(9); r.font.color.rgb = TEXT_LIGHT

def card_exact(slide, x, y, w, h, num, title, items, accent=SKY, bg=SURFACE):
    """Carte avec bordure Slate-200, bande d'accent de 3px et puces typées."""
    rect(slide, x, y, w, h, fill=bg, border=BORDER, rounded=True)
    # Bande supérieure
    top_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.06))
    top_bar.fill.solid(); top_bar.fill.fore_color.rgb = accent; top_bar.line.fill.background()

    # Numéro
    box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.14), Inches(1.5), Inches(0.28))
    tf = box.text_frame; tf.clear()
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = num
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = accent

    # Titre
    box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.44), Inches(w - 0.36), Inches(0.35))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = title
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    # Corps de texte avec labels en gras
    box = slide.shapes.add_textbox(Inches(x + 0.18), Inches(y + 0.85), Inches(w - 0.36), Inches(h - 0.95))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    
    for i, (bold_prefix, normal_text) in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run(); r1.text = bold_prefix + " "
        r1.font.name = "Segoe UI"; r1.font.size = Pt(10.5); r1.font.bold = True; r1.font.color.rgb = TEXT_MAIN
        r2 = p.add_run(); r2.text = normal_text
        r2.font.name = "Segoe UI"; r2.font.size = Pt(10.5); r2.font.color.rgb = TEXT_BODY


# ─────────────────────────── CONVERSIONS SLIDES EXACTES ─────────────────────

def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 1 : COUVERTURE & VISION (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 1)

    pill(s, "Ingénierie des Systèmes Agentiques Autonomes", 0.7, 0.45, 4.4, SKY, SKY_SOFT, SKY_BORDER)
    rect(s, 10.1, 0.45, 2.5, 0.28, fill=SURFACE_SUB, border=BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(10.1), Inches(0.48), Inches(2.5), Inches(0.22))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "Binôme : Ranim & Emna"
    r.font.name = "Segoe UI"; r.font.size = Pt(9.5); r.font.bold = True; r.font.color.rgb = TEXT_MUTED

    box = s.shapes.add_textbox(Inches(0.7), Inches(0.82), Inches(11.9), Inches(0.45))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Agentic AI for Social Media Management"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(24); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    box = s.shapes.add_textbox(Inches(0.7), Inches(1.3), Inches(11.9), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Plateforme SaaS multi-agents avec validation humaine obligatoire pour Instagram & Facebook"
    r.font.name = "Segoe UI"; r.font.size = Pt(12); r.font.color.rgb = TEXT_MUTED

    line(s, 0.7, 1.7, 12.6, 1.7, BORDER, 0.8)

    # Colonne Gauche : Pitch & 3 Badges Métriques
    pill(s, "Vision & Innovation", 0.7, 2.05, 2.2, LAVENDER, LAV_SOFT, LAV_BORDER)
    
    box = s.shapes.add_textbox(Inches(0.7), Inches(2.45), Inches(5.6), Inches(0.95))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    p = tf.paragraphs[0]
    r1 = p.add_run(); r1.text = "De la génération isolée à "
    r1.font.name = "Segoe UI Semibold"; r1.font.size = Pt(20); r1.font.bold = True; r1.font.color.rgb = TEXT_MAIN
    r2 = p.add_run(); r2.text = "l'orchestration intelligente"
    r2.font.name = "Segoe UI Semibold"; r2.font.size = Pt(20); r2.font.bold = True; r2.font.color.rgb = SKY
    r3 = p.add_run(); r3.text = " de bout en bout."
    r3.font.name = "Segoe UI Semibold"; r3.font.size = Pt(20); r3.font.bold = True; r3.font.color.rgb = TEXT_MAIN

    box = s.shapes.add_textbox(Inches(0.7), Inches(3.45), Inches(5.6), Inches(0.95))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Un écosystème autonome où 10 agents spécialisés collaborent, utilisent des outils temps réel, s'auto-évaluent et capitalisent sur chaque campagne via une mémoire vectorielle."
    r.font.name = "Segoe UI"; r.font.size = Pt(11.5); r.font.color.rgb = TEXT_MUTED

    # 3 Badges Métriques exacts du HTML
    metrics = [
        ("10", "Agents autonomes", SKY),
        ("1", "Orchestrateur LangGraph", LAVENDER),
        ("100%", "Human-in-the-Loop", MINT)
    ]
    for i, (val, label, col) in enumerate(metrics):
        mx = 0.7 + i * 1.9
        rect(s, mx, 4.65, 1.8, 1.15, fill=SURFACE, border=BORDER, rounded=True)
        box = s.shapes.add_textbox(Inches(mx + 0.1), Inches(4.8), Inches(1.6), Inches(0.45))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = val; r.font.name = "Segoe UI Semibold"; r.font.size = Pt(22); r.font.bold = True; r.font.color.rgb = col
        
        box = s.shapes.add_textbox(Inches(mx + 0.1), Inches(5.35), Inches(1.6), Inches(0.35))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = label; r.font.name = "Segoe UI"; r.font.size = Pt(9); r.font.color.rgb = TEXT_MUTED

    # Colonne Droite : Constellation Graphique (exact HTML)
    rect(s, 6.7, 2.0, 5.9, 4.8, fill=SURFACE_SUB, border=BORDER, rounded=True)
    
    # Hub Central LangGraph
    rect(s, 8.85, 3.8, 1.6, 1.1, fill=SKY_SOFT, border=SKY_BORDER, border_w=1.5, rounded=True)
    box = s.shapes.add_textbox(Inches(8.85), Inches(4.0), Inches(1.6), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "LangGraph"; r.font.name = "Segoe UI"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = SKY

    box = s.shapes.add_textbox(Inches(8.85), Inches(4.35), Inches(1.6), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "Orchestrateur"; r.font.name = "Segoe UI"; r.font.size = Pt(9.5); r.font.color.rgb = TEXT_MUTED

    # 8 Satellites
    satellites = [
        ("🏢 Business (1)", 7.0, 2.3, SKY, SKY_SOFT, SKY_BORDER),
        ("🔍 Research (2)", 10.6, 2.3, SKY, SKY_SOFT, SKY_BORDER),
        ("📅 Strategy (3)", 6.9, 3.3, LAVENDER, LAV_SOFT, LAV_BORDER),
        ("✍️ Content (4)", 10.7, 3.3, LAVENDER, LAV_SOFT, LAV_BORDER),
        ("🎨 Visual (5)", 7.0, 4.6, CORAL, CORAL_SOFT, CORAL_BORDER),
        ("🛡️ Quality (7)", 10.6, 4.6, AMBER, AMBER_SOFT, AMBER_BORDER),
        ("🚀 Publishing (8)", 7.4, 5.7, MINT, MINT_SOFT, MINT_BORDER),
        ("🧠 Learning (10)", 10.2, 5.7, MINT, MINT_SOFT, MINT_BORDER),
    ]
    for lbl, sx, sy, col, soft, bor in satellites:
        line(s, sx + 0.8, sy + 0.2, 9.65, 4.35, BORDER, 0.8)
        pill(s, lbl, sx, sy, 1.7, col, SURFACE, bor, h=0.4)

    footer(s, 1)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 2 : PROBLÉMATIQUE & RUPTURE AGENTIQUE (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 2)
    header(s, "02", "Problématique & Rupture", "Pourquoi une approche agentique ?",
           "D'un processus fragmenté et manuel vers un système autonome coordonné", "Ranim")

    # Carte Gauche : Le problème (Fond #FFFBFB, bordure corail)
    rect(s, 0.7, 1.95, 5.7, 4.8, fill=RGBColor(255, 251, 251), border=CORAL_BORDER, rounded=True)
    top1 = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.95), Inches(5.7), Inches(0.06))
    top1.fill.solid(); top1.fill.fore_color.rgb = CORAL; top1.line.fill.background()

    box = s.shapes.add_textbox(Inches(0.9), Inches(2.15), Inches(1.0), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "01"; r.font.name = "Segoe UI Semibold"; r.font.size = Pt(18); r.font.bold = True; r.font.color.rgb = CORAL

    box = s.shapes.add_textbox(Inches(0.9), Inches(2.5), Inches(5.3), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "La réalité actuelle & les limites de l'IA classique"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13.5); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    # Bullets Gauche
    bullets_left = [
        ("Fragmentation extrême :", "Gérer une marque exige veille, calendrier, rédaction, formats visuels, tags et modération — des outils disparates sans lien."),
        ("Le piège du simple prompt :", "« Génère-moi 5 posts » produit du contenu générique, hors charte graphique, sans sources vérifiées et sans mémoire."),
        ("Absence d'audit critique :", "Le modèle livre son premier jet sans relecture, sans vérification des règles Meta ni évaluation contradictoire.")
    ]
    box = s.shapes.add_textbox(Inches(0.9), Inches(2.95), Inches(5.3), Inches(2.5))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    for i, (b_lead, b_rest) in enumerate(bullets_left):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run(); r1.text = "• " + b_lead + " "
        r1.font.name = "Segoe UI"; r1.font.size = Pt(10.5); r1.font.bold = True; r1.font.color.rgb = TEXT_MAIN
        r2 = p.add_run(); r2.text = b_rest
        r2.font.name = "Segoe UI"; r2.font.size = Pt(10.5); r2.font.color.rgb = TEXT_BODY

    # Encadré warning
    rect(s, 0.9, 5.65, 5.3, 0.85, fill=SURFACE, border=CORAL_BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(1.05), Inches(5.75), Inches(5.0), Inches(0.65))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = "⚠️ Absence de contrôle : Aucun système réflexif de vérification ni boucle de rétroaction sur la performance passée."
    r.font.name = "Segoe UI"; r.font.size = Pt(10); r.font.bold = True; r.font.color.rgb = CORAL

    # Carte Droite : La solution Agentic (Fond #F8FAFD, bordure ciel)
    rect(s, 6.9, 1.95, 5.7, 4.8, fill=RGBColor(248, 250, 253), border=SKY_BORDER, rounded=True)
    top2 = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(6.9), Inches(1.95), Inches(5.7), Inches(0.06))
    top2.fill.solid(); top2.fill.fore_color.rgb = SKY; top2.line.fill.background()

    box = s.shapes.add_textbox(Inches(7.1), Inches(2.15), Inches(1.0), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "02"; r.font.name = "Segoe UI Semibold"; r.font.size = Pt(18); r.font.bold = True; r.font.color.rgb = SKY

    box = s.shapes.add_textbox(Inches(7.1), Inches(2.5), Inches(5.3), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Notre rupture : Les Patrons Agentiques"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13.5); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    bullets_right = [
        ("Planning Pattern :", "L'objectif global est décomposé en sous-stratégies et calendrier éditorial équilibré."),
        ("Tool Use & Multimodalité :", "Recherche web en direct pour les tendances réelles et génération visuelle aux ratios Meta (1:1, 4:5)."),
        ("Reflection & Critic :", "Un agent auditeur qualité inspecte le résultat et ordonne des réécritures ciblées.")
    ]
    box = s.shapes.add_textbox(Inches(7.1), Inches(2.95), Inches(5.3), Inches(2.5))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    for i, (b_lead, b_rest) in enumerate(bullets_right):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(8)
        r1 = p.add_run(); r1.text = "• " + b_lead + " "
        r1.font.name = "Segoe UI"; r1.font.size = Pt(10.5); r1.font.bold = True; r1.font.color.rgb = TEXT_MAIN
        r2 = p.add_run(); r2.text = b_rest
        r2.font.name = "Segoe UI"; r2.font.size = Pt(10.5); r2.font.color.rgb = TEXT_BODY

    # Encadré cible
    rect(s, 7.1, 5.65, 5.3, 0.85, fill=SURFACE, border=SKY_BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(7.25), Inches(5.75), Inches(5.0), Inches(0.65))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run(); r.text = "🎯 Gouvernance : Aucune publication sans approbation humaine certifiée (Human-in-the-Loop) et mémoire vectorielle continue."
    r.font.name = "Segoe UI"; r.font.size = Pt(10); r.font.bold = True; r.font.color.rgb = SKY

    footer(s, 2)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 3 : ARCHITECTURE SAAS & MULTI-TENANT (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 3)
    header(s, "03", "Architecture Système", "Architecture SaaS Multi-Tenant & Contrat d'État",
           "Isolation stricte des entreprises clientes et synchronisation via PostState", "Ranim")

    # 4 Cartes Horizontales
    stack = [
        ("Frontend", "React + TypeScript", "Validation HITL, preview & calendrier éditorial", SKY, SKY_SOFT, SKY_BORDER),
        ("Backend API", "FastAPI (Python)", "Gestion multi-tenant, auth & routes REST", LAVENDER, LAV_SOFT, LAV_BORDER),
        ("Données & Vecteurs", "PostgreSQL + pgvector", "Persistance checkpointer & mémoire sémantique", MINT, MINT_SOFT, MINT_BORDER),
        ("Asynchrone", "Celery + Redis", "Programmation différée & Meta Graph API", AMBER, AMBER_SOFT, AMBER_BORDER),
    ]
    for i, (p_txt, title, desc, col, soft, bor) in enumerate(stack):
        bx = 0.7 + i * 3.0
        rect(s, bx, 1.95, 2.85, 2.3, fill=SURFACE, border=BORDER, rounded=True)
        pill(s, p_txt, bx + 0.2, 2.15, 2.45, col, soft, bor)
        box = s.shapes.add_textbox(Inches(bx + 0.15), Inches(2.6), Inches(2.55), Inches(0.35))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = title; r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

        box = s.shapes.add_textbox(Inches(bx + 0.15), Inches(3.0), Inches(2.55), Inches(1.1))
        tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
        r = p.add_run(); r.text = desc; r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_MUTED

    # 2 Panneaux Inférieurs (PostState et Multi-Tenant)
    rect(s, 0.7, 4.5, 5.75, 2.25, fill=SURFACE_SUB, border=BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(0.9), Inches(4.7), Inches(5.35), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "📦 Contrat d'Interface : PostState (TypedDict)"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    box = s.shapes.add_textbox(Inches(0.9), Inches(5.1), Inches(5.35), Inches(1.5))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Chaque agent est une fonction pure recevant l'état complet et retournant uniquement ses mutations. Garantit l'absence d'effets de bord et la traçabilité intégrale du cycle de vie du post.\n\nChamps clés : brand_profile, research_report, content_plan, post_draft, visual_asset, quality_report, decision, approved_version."
    r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_BODY

    rect(s, 6.85, 4.5, 5.75, 2.25, fill=SURFACE_SUB, border=BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(7.05), Inches(4.7), Inches(5.35), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "🔒 Sécurité & Isolation Multi-Tenant"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    box = s.shapes.add_textbox(Inches(7.05), Inches(5.1), Inches(5.35), Inches(1.5))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Chaque entreprise possède son tenant_id étanche. Les tokens d'accès Meta OAuth sont chiffrés au repos (AES-256) et ne transitent jamais côté client.\n\nContrôle strict : Le backend revérifie les droits et la signature d'approbation avant tout envoi vers Instagram ou Facebook."
    r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_BODY

    footer(s, 3)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 4 : CHAÎNE STRATÉGIQUE AMONT (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 4)
    header(s, "04", "Chaîne Stratégique Amont", "Comprendre la Marque, Veiller & Planifier",
           "Construire des fondations éditoriales solides avant la moindre ligne de texte", "Ranim")

    agents_amont = [
        ("Agent 1", "Business Understanding", [
            ("Mission :", "Analyser la marque et formaliser son identité structurée."),
            ("Entrées :", "Description, URLs, documents, cibles et catalogues."),
            ("Sortie Pydantic :", "brand_profile (ton, cibles démographiques, palette HEX, promesse)."),
            ("Rôle :", "Réutilisé par l'ensemble des 9 autres agents du système.")
        ], SKY),
        ("Agent 2", "Research Agent (Tool Use)", [
            ("Mission :", "Capter les opportunités réelles sur le marché en direct."),
            ("Outil :", "API de recherche web autorisée pour auditer les tendances et concurrents."),
            ("Sortie :", "research_report avec sources vérifiées et angles à fort potentiel."),
            ("Rôle :", "Élimine les hallucinations et ancre le post dans l'actualité.")
        ], LAVENDER),
        ("Agent 3", "Strategy (Planning Pattern)", [
            ("Mission :", "Convertir la veille en planning d'action équilibré."),
            ("Mémoire :", "Interroge pgvector pour intégrer les succès passés."),
            ("Sortie :", "content_plan (calendrier, formats, ratio éducatif/promo/conversationnel)."),
            ("Rôle :", "Découpe l'objectif global en unités d'action concrètes.")
        ], MINT)
    ]
    for i, (num, tit, items, col) in enumerate(agents_amont):
        cx = 0.7 + i * 4.05
        card_exact(s, cx, 1.95, 3.8, 4.0, num, tit, items, accent=col)

    # Bandeau Résultat Exact HTML
    rect(s, 0.7, 6.15, 11.9, 0.7, fill=LAV_SOFT, border=LAV_BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(0.9), Inches(6.32), Inches(8.5), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "⚡ Résultat de la chaîne amont : Un brief structuré et contextualisé prêt pour la rédaction"
    r.font.name = "Segoe UI"; r.font.size = Pt(11.5); r.font.bold = True; r.font.color.rgb = LAVENDER

    pill(s, "brand_profile + content_plan", 9.4, 6.3, 3.0, LAVENDER, SURFACE, LAV_BORDER, h=0.36)

    footer(s, 4)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 5 : CRÉATION MULTIMODALE & MOCKUP INSTAGRAM (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 5)
    header(s, "05", "Création Multimodale", "Génération de Texte, Visuels & Optimisation SEO",
           "Rendu réaliste respectant les codes et formats d'Instagram & Facebook", "Emna & Ranim")

    # Colonne Gauche : 3 Cartes créatives empilées
    crea_cards = [
        ("Agent 4 : Content Generation (Ranim)",
         "Prompts few-shot contraints par Pydantic. Rédaction de hooks percutants, corps de texte et call-to-action (CTA). Variantes séparées Instagram vs Facebook.", SKY, SKY_SOFT, SKY_BORDER),
        ("Agent 5 : Visual Generation (Emna)",
         "Prompt crafting automatique basé sur les couleurs HEX et le style du brand_profile. Ratios adaptés : 1:1 (carré) et 4:5 (feed vertical).", CORAL, CORAL_SOFT, CORAL_BORDER),
        ("Agent 6 : SEO & Optimization (Ranim)",
         "Sélection algorithmique de hashtags de niche et de volume. Vérification des limites de caractères et calibrage sémantique.", MINT, MINT_SOFT, MINT_BORDER),
    ]
    for i, (tit, body, col, soft, bor) in enumerate(crea_cards):
        cy = 1.95 + i * 1.55
        rect(s, 0.7, cy, 7.1, 1.4, fill=SURFACE, border=BORDER, rounded=True)
        # Accent barre supérieure
        bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(cy), Inches(7.1), Inches(0.04))
        bar.fill.solid(); bar.fill.fore_color.rgb = col; bar.line.fill.background()

        box = s.shapes.add_textbox(Inches(0.9), Inches(cy + 0.14), Inches(6.7), Inches(0.3))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
        r = p.add_run(); r.text = tit; r.font.name = "Segoe UI Semibold"; r.font.size = Pt(12.5); r.font.bold = True; r.font.color.rgb = col

        box = s.shapes.add_textbox(Inches(0.9), Inches(cy + 0.48), Inches(6.7), Inches(0.8))
        tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
        r = p.add_run(); r.text = body; r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_BODY

    # Colonne Droite : MOCKUP INSTAGRAM EXACTEMENT COMME DANS LE HTML
    rect(s, 8.1, 1.95, 4.5, 4.8, fill=SURFACE, border=BORDER_DARK, rounded=True)

    # Avatar circulaire & Nom
    oval(s, 8.35, 2.15, 0.45, 0.45, fill=CORAL, border=None)
    box = s.shapes.add_textbox(Inches(8.35), Inches(2.2), Inches(0.45), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "E"; r.font.name = "Segoe UI"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = SURFACE

    box = s.shapes.add_textbox(Inches(8.9), Inches(2.14), Inches(3.5), Inches(0.24))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "éco_naturel_paris"; r.font.name = "Segoe UI"; r.font.size = Pt(11); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    box = s.shapes.add_textbox(Inches(8.9), Inches(2.36), Inches(3.5), Inches(0.2))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Paris, France • Sponsorisé"; r.font.name = "Segoe UI"; r.font.size = Pt(8.5); r.font.color.rgb = TEXT_LIGHT

    # Zone Visuelle 1:1 avec cadre et dégradé doux
    rect(s, 8.35, 2.7, 4.0, 2.05, fill=RGBColor(238, 242, 255), border=RGBColor(199, 210, 254), rounded=True)
    box = s.shapes.add_textbox(Inches(8.35), Inches(3.05), Inches(4.0), Inches(0.4))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "🌿"; r.font.size = Pt(24)

    box = s.shapes.add_textbox(Inches(8.35), Inches(3.55), Inches(4.0), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "Génération Visuelle Format 1:1"; r.font.name = "Segoe UI"; r.font.size = Pt(11); r.font.bold = True; r.font.color.rgb = RGBColor(79, 70, 229)

    box = s.shapes.add_textbox(Inches(8.35), Inches(3.85), Inches(4.0), Inches(0.25))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = "Palette : #2D6A4F & #D8F3DC"; r.font.name = "Segoe UI"; r.font.size = Pt(9); r.font.color.rgb = RGBColor(99, 102, 241)

    # Légende & Hashtags
    box = s.shapes.add_textbox(Inches(8.35), Inches(4.85), Inches(4.0), Inches(1.1))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Découvrez notre nouvelle formule 100% bio certifiée pour révéler l'éclat naturel de votre peau dès la première semaine ! ✨"
    r.font.name = "Segoe UI"; r.font.size = Pt(9.5); r.font.color.rgb = TEXT_BODY

    box = s.shapes.add_textbox(Inches(8.35), Inches(5.95), Inches(4.0), Inches(0.45))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "#SoinsBio #BeauteNaturelle #SkincareRoutine #GreenCosmetics"
    r.font.name = "Segoe UI"; r.font.size = Pt(9); r.font.bold = True; r.font.color.rgb = SKY

    footer(s, 5)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 6 : PATRON REFLECTION & QUALITÉ (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 6)
    header(s, "06", "Patron Agentique : Reflection", "Agent 7 : Quality Control & Boucle de Révision",
           "Évaluer, critiquer et ordonner des corrections avant toute intervention humaine", "Emna")

    # Carte Gauche : Grille d'Audit Multicritère Automatisée
    rect(s, 0.7, 1.95, 5.75, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(0.9), Inches(2.15), Inches(5.35), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "📋 Grille d'Audit Multicritère Automatisée"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(14); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    criteres_html = [
        ("Conformité avec le Brand Profile", "95 / 100", MINT),
        ("Véracité factuelle (détection d'hallucinations)", "Conforme", MINT),
        ("Respect des politiques publicitaires Meta", "Validé", MINT),
        ("Cohérence visuel / message textuel", "82 / 100", AMBER),
    ]
    for i, (label, score, sc_col) in enumerate(criteres_html):
        cy = 2.8 + i * 0.95
        rect(s, 0.9, cy, 5.35, 0.7, fill=SURFACE_SUB, border=BORDER, rounded=True)
        box = s.shapes.add_textbox(Inches(1.05), Inches(cy + 0.18), Inches(3.8), Inches(0.35))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
        r = p.add_run(); r.text = label; r.font.name = "Segoe UI"; r.font.size = Pt(11); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

        box = s.shapes.add_textbox(Inches(4.6), Inches(cy + 0.18), Inches(1.5), Inches(0.35))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.RIGHT
        r = p.add_run(); r.text = score; r.font.name = "Segoe UI"; r.font.size = Pt(11.5); r.font.bold = True; r.font.color.rgb = sc_col

    # Carte Droite : Décision Binaire & Garde-Fou
    rect(s, 6.85, 1.95, 5.75, 4.8, fill=RGBColor(255, 253, 249), border=AMBER_BORDER, rounded=True)
    top_amb = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(6.85), Inches(1.95), Inches(5.75), Inches(0.06))
    top_amb.fill.solid(); top_amb.fill.fore_color.rgb = AMBER; top_amb.line.fill.background()

    box = s.shapes.add_textbox(Inches(7.05), Inches(2.15), Inches(1.5), Inches(0.28))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Feedback Loop"; r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = AMBER

    box = s.shapes.add_textbox(Inches(7.05), Inches(2.45), Inches(5.35), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Décision binaire : Accept vs Revise"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(14); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    box = s.shapes.add_textbox(Inches(7.05), Inches(2.95), Inches(5.35), Inches(1.8))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r1 = p.add_run(); r1.text = "• Si décision == 'accept' : "
    r1.font.name = "Segoe UI"; r1.font.size = Pt(10.5); r1.font.bold = True; r1.font.color.rgb = MINT
    r2 = p.add_run(); r2.text = "Le post est certifié conforme et transmis sans délai à la validation humaine.\n\n"
    r2.font.name = "Segoe UI"; r2.font.size = Pt(10.5); r2.font.color.rgb = TEXT_BODY

    p2 = tf.add_paragraph()
    r3 = p2.add_run(); r3.text = "• Si décision == 'revise' : "
    r3.font.name = "Segoe UI"; r3.font.size = Pt(10.5); r3.font.bold = True; r3.font.color.rgb = CORAL
    r4 = p2.add_run(); r4.text = "L'Agent Qualité produit des consignes de correction explicites renvoyées à l'Agent 4 (texte) ou à l'Agent 5 (image)."
    r4.font.name = "Segoe UI"; r4.font.size = Pt(10.5); r4.font.color.rgb = TEXT_BODY

    # Garde-Fou anti-dérive
    rect(s, 7.05, 4.9, 5.35, 1.6, fill=SURFACE, border=AMBER_BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(7.25), Inches(5.05), Inches(4.95), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "🛡️ Garde-fou anti-dérive (Sécurité de coût)"
    r.font.name = "Segoe UI"; r.font.size = Pt(12); r.font.bold = True; r.font.color.rgb = AMBER

    box = s.shapes.add_textbox(Inches(7.25), Inches(5.4), Inches(4.95), Inches(1.0))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "La boucle de réécriture autonome est plafonnée à 2 itérations maximum. Si le seuil n'est pas atteint, le cas est escaladé à l'humain avec les anomalies signalées. Aucun risque de boucle infinie."
    r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_BODY

    footer(s, 6)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 7 : ORCHESTRATION & MOCKUP HITL (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 7)
    header(s, "07", "Orchestration & Sécurité", "Orchestrateur LangGraph & Human-in-the-Loop",
           "Interruption native du graphe d'état et reprise sécurisée sur validation", "Emna & Ranim")

    # Colonne Gauche : StateGraph & Règle Sécurité
    rect(s, 0.7, 1.95, 5.75, 2.2, fill=SURFACE, border=BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(0.9), Inches(2.15), Inches(5.35), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "🧠 StateGraph avec persistance PostgreSQL"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = SKY

    box = s.shapes.add_textbox(Inches(0.9), Inches(2.55), Inches(5.35), Inches(1.4))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "LangGraph gère l'ordonnancement séquentiel et les branches conditionnelles. Grâce au PostgresCheckpointer, l'état complet est sauvegardé lors de l'appel interrupt().\n\nLe workflow se suspend sans consommer de mémoire active."
    r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_BODY

    rect(s, 0.7, 4.4, 5.75, 2.35, fill=RGBColor(255, 251, 251), border=CORAL_BORDER, border_w=1.2, rounded=True)
    # Bordure gauche accent corail
    cor_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(4.4), Inches(0.08), Inches(2.35))
    cor_bar.fill.solid(); cor_bar.fill.fore_color.rgb = CORAL; cor_bar.line.fill.background()

    box = s.shapes.add_textbox(Inches(0.95), Inches(4.6), Inches(5.3), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "🔒 Règle de sécurité incontournable"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(13); r.font.bold = True; r.font.color.rgb = CORAL

    box = s.shapes.add_textbox(Inches(0.95), Inches(5.0), Inches(5.3), Inches(1.5))
    tf = box.text_frame; tf.clear(); tf.word_wrap = True; p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Toute modification apportée au post après validation invalide instantanément la signature d'approbation (approved_version).\n\nL'API backend refuse catégoriquement tout envoi vers Meta sans re-certification complète par un utilisateur autorisé."
    r.font.name = "Segoe UI"; r.font.size = Pt(10.5); r.font.color.rgb = TEXT_BODY

    # Colonne Droite : MOCKUP RÉALISTE HITL (Exact HTML)
    rect(s, 6.85, 1.95, 5.75, 4.8, fill=SURFACE, border=BORDER, rounded=True)
    
    box = s.shapes.add_textbox(Inches(7.1), Inches(2.15), Inches(3.2), Inches(0.3))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "Panneau d'approbation humaine"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(12); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    pill(s, "En attente de décision", 10.2, 2.15, 2.2, AMBER, AMBER_SOFT, AMBER_BORDER, h=0.26)

    # 4 Boutons Interactifs HITL
    hitl_btns = [
        ("✓ Approuver la publication", "Vers Publishing Agent", MINT, MINT_SOFT, MINT_BORDER),
        ("✏️ Éditer le texte ou visuel", "Re-validation requise", SKY, SKY_SOFT, SKY_BORDER),
        ("🔄 Demander une révision", "Retour Agent 4/5", AMBER, AMBER_SOFT, AMBER_BORDER),
        ("✕ Rejeter définitivement", "Archivage sans envoi", CORAL, CORAL_SOFT, CORAL_BORDER)
    ]
    for i, (b_title, sub, col, soft, bor) in enumerate(hitl_btns):
        by = 2.65 + i * 0.95
        rect(s, 7.1, by, 5.25, 0.75, fill=soft, border=bor, border_w=1.2, rounded=True)
        box = s.shapes.add_textbox(Inches(7.3), Inches(by + 0.18), Inches(3.2), Inches(0.35))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
        r = p.add_run(); r.text = b_title; r.font.name = "Segoe UI"; r.font.size = Pt(11.5); r.font.bold = True; r.font.color.rgb = col

        box = s.shapes.add_textbox(Inches(10.2), Inches(by + 0.2), Inches(2.0), Inches(0.35))
        tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]; p.alignment = PP_ALIGN.RIGHT
        r = p.add_run(); r.text = sub; r.font.name = "Segoe UI"; r.font.size = Pt(9.5); r.font.color.rgb = TEXT_MUTED

    footer(s, 7)

    # ═════════════════════════════════════════════════════════════════════════
    # SLIDE 8 : FERMETURE DE LA BOUCLE & 6 PATRONS (Exact HTML)
    # ═════════════════════════════════════════════════════════════════════════
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_slide_bg(s)
    draw_top_progress_bar(s, 8)
    header(s, "08", "Fermeture de la Boucle", "Publication Meta, Analytics & Mémoire Vectorielle",
           "Un système qui apprend de ses performances pour perfectionner les stratégies futures", "Emna")

    agents_aval = [
        ("Agent 8", "Publishing Agent", [
            ("Planification :", "Via Celery + Redis."),
            ("APIs :", "Appels sécurisés aux APIs officielles Meta (Instagram Graph API & Facebook Page API)."),
            ("Traçabilité :", "Suivi indépendant du succès par réseau social.")
        ], SKY),
        ("Agent 9", "Analytics Agent", [
            ("Métriques :", "Collecte asynchrone : portée, impressions, clics, commentaires et partages."),
            ("Agrégation :", "Rapports consolidés par post et campagne pour alimenter la prise de décision.")
        ], LAVENDER),
        ("Agent 10", "Learning (pgvector)", [
            ("Analyse :", "Identification des corrélations de succès (thèmes, formats, horaires)."),
            ("Mémoire :", "Enregistrement d'embeddings dans brand_memories."),
            ("Boucle :", "Nourrit l'Agent 3 lors des prochaines campagnes.")
        ], MINT)
    ]
    for i, (num, tit, items, col) in enumerate(agents_aval):
        cx = 0.7 + i * 4.05
        card_exact(s, cx, 1.95, 3.8, 3.75, num, tit, items, accent=col)

    # Bandeau Récapitulatif avec les 6 Badges HTML
    rect(s, 0.7, 5.95, 11.9, 0.9, fill=SURFACE_SUB, border=BORDER, rounded=True)
    box = s.shapes.add_textbox(Inches(0.9), Inches(6.25), Inches(4.5), Inches(0.35))
    tf = box.text_frame; tf.clear(); p = tf.paragraphs[0]
    r = p.add_run(); r.text = "🎯 6 Patrons Agentiques Déployés dans le Projet :"
    r.font.name = "Segoe UI Semibold"; r.font.size = Pt(11); r.font.bold = True; r.font.color.rgb = TEXT_MAIN

    patrons_list = [
        ("Planning", SKY, SKY_SOFT, SKY_BORDER),
        ("Tool Use", LAVENDER, LAV_SOFT, LAV_BORDER),
        ("Reflection", AMBER, AMBER_SOFT, AMBER_BORDER),
        ("Multi-Agent", CORAL, CORAL_SOFT, CORAL_BORDER),
        ("HITL", MINT, MINT_SOFT, MINT_BORDER),
        ("Memory", SKY, SKY_SOFT, SKY_BORDER),
    ]
    for i, (p_name, col, soft, bor) in enumerate(patrons_list):
        px = 5.4 + i * 1.18
        pill(s, p_name, px, 6.25, 1.12, col, soft, bor, h=0.28)

    footer(s, 8)

    # Sauvegarde
    out = r"c:\Users\dell\agentic-social-media\Agentic_AI_Social_Media_HTML_Borders.pptx"
    prs.save(out)
    print(f"Presentation sauvegardee avec succes : {out}")

if __name__ == "__main__":
    build_presentation()
