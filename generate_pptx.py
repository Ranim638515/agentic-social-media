"""
Générateur de présentation : Agentic AI for Social Media Management
Format : Thème Clair, Éditorial, Moderne & Humain (PowerPoint 16:9)
Binôme : Ranim & Emna
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR

# ─────────────────────────── Palette Éditoriale Claire ──────────────────────────────
BG          = RGBColor(248, 250, 252)  # Blanc cassé / Gris très doux
SURFACE     = RGBColor(255, 255, 255)  # Blanc pur
SURFACE_ALT = RGBColor(241, 245, 249)  # Slate 100
BORDER      = RGBColor(226, 232, 240)  # Bordure fine Slate 200
BORDER_DARK = RGBColor(203, 213, 225)  # Slate 300

TEXT_MAIN   = RGBColor(15, 23, 42)     # Slate 900 (Titres forts)
TEXT_BODY   = RGBColor(51, 65, 85)     # Slate 700 (Corps lisible)
TEXT_MUTED  = RGBColor(100, 116, 139)  # Slate 500 (Secondaire)
TEXT_LIGHT  = RGBColor(148, 163, 184)  # Slate 400 (Métadonnées)

# Accents pastel & vibrants modérés
SKY         = RGBColor(2, 132, 199)    # Bleu ciel professionnel
SKY_SOFT    = RGBColor(224, 242, 254)  # Fond pastel bleu
LAVENDER    = RGBColor(139, 92, 246)   # Lavande doux
LAV_SOFT    = RGBColor(237, 233, 254)  # Fond pastel lavande
MINT        = RGBColor(5, 150, 105)    # Vert menthe
MINT_SOFT   = RGBColor(209, 250, 229)  # Fond pastel menthe
CORAL       = RGBColor(225, 29, 72)    # Corail
CORAL_SOFT  = RGBColor(255, 228, 230)  # Fond pastel corail
AMBER       = RGBColor(217, 119, 6)    # Ambre chaleureux
AMBER_SOFT  = RGBColor(254, 243, 199)  # Fond pastel ambre

# ─────────────────────────── Helpers Graphiques ───────────────────────────────

def set_bg(slide, color=BG):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color

def add_box(slide, x, y, w, h, fill=SURFACE, border=BORDER, border_w=1.0, rounded=True):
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

def add_text(slide, text, x, y, w, h, size=14, color=TEXT_BODY, bold=False,
             italic=False, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.TOP, font="Segoe UI"):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.clear()
    tf.word_wrap = True
    tf.margin_left = Inches(0.08)
    tf.margin_right = Inches(0.08)
    tf.margin_top = Inches(0.06)
    tf.margin_bottom = Inches(0.06)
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

def pill(slide, text, x, y, w=2.4, color=SKY, bg_color=SKY_SOFT, h=0.28):
    add_box(slide, x, y, w, h, fill=bg_color, border=color, border_w=1.0, rounded=True)
    add_text(slide, text.upper(), x, y + 0.01, w, h - 0.02, size=8.5, color=color,
             bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

def header(slide, num, section, title, subtitle=None):
    pill(slide, f"{num:02d} • {section}", 0.6, 0.4, 2.3, LAVENDER, LAV_SOFT)
    add_text(slide, title, 0.6, 0.78, 12.0, 0.58, size=24, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    if subtitle:
        add_text(slide, subtitle, 0.6, 1.38, 12.0, 0.35, size=12, color=TEXT_MUTED)
    # Ligne fine séparatrice
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.6), Inches(1.8), Inches(12.7), Inches(1.8))
    line.line.color.rgb = BORDER
    line.line.width = Pt(0.8)

def footer(slide, num, speaker):
    line = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(0.6), Inches(7.05), Inches(12.7), Inches(7.05))
    line.line.color.rgb = BORDER
    line.line.width = Pt(0.8)
    add_text(slide, "Agentic AI • Social Media Management — Soutenance Projets 2026", 0.6, 7.12, 6.0, 0.25, size=9, color=TEXT_LIGHT)
    add_text(slide, f"Présenté par {speaker} • Slide {num:02d} / 08", 8.0, 7.12, 4.7, 0.25, size=9, color=TEXT_LIGHT, align=PP_ALIGN.RIGHT)

def card(slide, x, y, w, h, num_str, title, lines, accent=SKY, bg=SURFACE):
    add_box(slide, x, y, w, h, fill=bg, border=BORDER, border_w=1.0, rounded=True)
    # Accent bar supérieure
    accent_bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(0.08))
    accent_bar.fill.solid()
    accent_bar.fill.fore_color.rgb = accent
    accent_bar.line.fill.background()
    
    # Numéro et titre
    add_text(slide, num_str, x + 0.15, y + 0.15, 0.7, 0.3, size=12, color=accent, bold=True)
    add_text(slide, title, x + 0.15, y + 0.45, w - 0.3, 0.35, size=13, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    
    # Texte
    full_body = "\n\n".join(lines)
    add_text(slide, full_body, x + 0.15, y + 0.85, w - 0.3, h - 0.95, size=10.5, color=TEXT_BODY)

def connector(slide, x1, y1, x2, y2, color=BORDER_DARK, width=1.5):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    return c

# ─────────────────────────── SLIDES ──────────────────────────────────────────

def build_presentation():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    # ── SLIDE 1 : COUVERTURE ─────────────────────────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    
    # Décoration douce
    shape = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(9.5), Inches(0.5), Inches(3.2), Inches(3.2))
    shape.fill.solid(); shape.fill.fore_color.rgb = SKY_SOFT; shape.line.fill.background()
    
    pill(s, "Ingénierie des Systèmes Agentiques Autonomes", 0.8, 1.0, 4.4, SKY, SKY_SOFT)
    add_text(s, "Agentic AI for Social Media", 0.8, 1.5, 9.0, 0.9, size=40, color=TEXT_MAIN, bold=True, font="Segoe UI Semibold")
    add_text(s, "Management", 0.8, 2.3, 7.0, 0.7, size=36, color=SKY, bold=True, font="Segoe UI Semibold")
    
    add_text(s, "Plateforme SaaS multi-agents avec validation humaine (Human-in-the-Loop)\npour automatiser la création et la gestion de publications Instagram et Facebook.",
             0.8, 3.2, 8.2, 0.8, size=14, color=TEXT_MUTED)

    # Métadonnées
    add_box(s, 0.8, 4.3, 8.2, 1.1, fill=SURFACE, border=BORDER, rounded=True)
    add_text(s, "BINÔME : RANIM & EMNA", 1.0, 4.45, 4.0, 0.25, size=10, color=LAVENDER, bold=True)
    add_text(s, "10 Agents Spécialisés • 1 Orchestrateur LangGraph • Mémoire vectorielle pgvector", 1.0, 4.8, 7.8, 0.35, size=12, color=TEXT_BODY)

    # Badge visuel droit
    add_box(s, 9.5, 2.2, 3.0, 3.2, fill=SURFACE, border=BORDER, rounded=True)
    add_text(s, "ÉCOSYSTÈME AGENTIQUE", 9.7, 2.4, 2.6, 0.25, size=9.5, color=SKY, bold=True, align=PP_ALIGN.CENTER)
    add_text(s, "• Planning (Stratégie)\n• Tool Use (Web & Vision)\n• Reflection (Contrôle QA)\n• Collaboration Multi-Agents\n• Human-in-the-Loop (HITL)\n• Mémoire Épisodique",
             9.7, 2.8, 2.6, 2.4, size=11, color=TEXT_BODY)

    footer(s, 1, "Ranim & Emna")

    # ── SLIDE 2 : PROBLÉMATIQUE & RUPTURE ─────────────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 2, "Problématique", "Pourquoi une approche agentique ?", "Les limites des générateurs simples face aux exigences d'une marque")

    # Carte gauche : Problème classique
    add_box(s, 0.8, 2.1, 5.6, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Approche Traditionnelle", 1.0, 2.3, 2.6, CORAL, CORAL_SOFT)
    add_text(s, "La fragmentation & l'absence de gouvernance", 1.0, 2.75, 5.2, 0.4, size=15, color=TEXT_MAIN, bold=True)
    add_text(s, "• Génération isolée : Un simple prompt sans ancrage dans l'ADN de la marque.\n\n• Pas de veille temps réel : Risque d'hallucination ou de sujets obsolètes.\n\n• Absence d'évaluation critique : Le texte est publié sans relecture formelle.\n\n• Aucune mémoire : Les succès passés sont oubliés au prompt suivant.",
             1.0, 3.3, 5.2, 3.2, size=12, color=TEXT_BODY)

    # Carte droite : Rupture Agentic
    add_box(s, 6.9, 2.1, 5.6, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Notre Solution Agentique", 7.1, 2.3, 2.6, SKY, SKY_SOFT)
    add_text(s, "Coordination, Outils & Human-in-the-Loop", 7.1, 2.75, 5.2, 0.4, size=15, color=TEXT_MAIN, bold=True)
    add_text(s, "• Planning rigoureux : Décomposition de l'objectif en calendrier éditorial structuré.\n\n• Tool Use multiversion : Recherche web pour sourcer les tendances + rendu visuel.\n\n• Patron Reflection : L'Agent QA inspecte et renvoie des corrections ciblées.\n\n• Mémoire continue : pgvector capitalise sur les KPIs pour les futures campagnes.",
             7.1, 3.3, 5.2, 3.2, size=12, color=TEXT_BODY)

    footer(s, 2, "Ranim")

    # ── SLIDE 3 : ARCHITECTURE SAAS ───────────────────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 3, "Architecture", "Une architecture SaaS robuste & multi-tenant", "Isolation stricte des données et synchronisation via PostState")

    # 4 Blocs
    blocs = [
        ("React + TypeScript", "Frontend", "Interface de validation HITL,\naperçu des posts et calendrier.", SKY, SKY_SOFT),
        ("FastAPI (Python)", "Backend API", "Gestion multi-tenant, auth,\net endpoints de reprise du workflow.", LAVENDER, LAV_SOFT),
        ("PostgreSQL + pgvector", "Stockage & Vecteurs", "Persistance d'état LangGraph,\net mémoire épisodique des marques.", MINT, MINT_SOFT),
        ("Celery + Redis", "Tâches Asynchrones", "Planification différée et appels\nsécurisés à l'API Meta Graph.", AMBER, AMBER_SOFT),
    ]
    for i, (titre, sous, desc, col, soft) in enumerate(blocs):
        bx = 0.8 + i * 2.95
        add_box(s, bx, 2.1, 2.75, 2.2, fill=SURFACE, border=BORDER, rounded=True)
        pill(s, sous, bx + 0.15, 2.25, 2.45, col, soft)
        add_text(s, titre, bx + 0.15, 2.65, 2.45, 0.35, size=13, color=TEXT_MAIN, bold=True)
        add_text(s, desc, bx + 0.15, 3.1, 2.45, 1.1, size=10.5, color=TEXT_MUTED)

    # 2 Panneaux bas
    add_box(s, 0.8, 4.6, 5.75, 2.1, fill=SURFACE_ALT, border=BORDER, rounded=True)
    add_text(s, "📦 Contrat d'Interface : PostState (TypedDict)", 1.0, 4.75, 5.3, 0.3, size=13, color=TEXT_MAIN, bold=True)
    add_text(s, "Objet d'état unique partagé entre les nœuds LangGraph. Chaque agent lit les données nécessaires (ex. brand_profile) et retourne uniquement les champs qu'il enrichit (ex. post_draft). Aucun effet de bord.",
             1.0, 5.15, 5.3, 1.3, size=11, color=TEXT_BODY)

    add_box(s, 6.75, 4.6, 5.75, 2.1, fill=SURFACE_ALT, border=BORDER, rounded=True)
    add_text(s, "🔒 Sécurité & Isolation Multi-Tenant", 6.95, 4.75, 5.3, 0.3, size=13, color=TEXT_MAIN, bold=True)
    add_text(s, "Chaque entreprise cliente possède un espace logique étanche via tenant_id. Les jetons d'accès Meta OAuth sont chiffrés au repos (AES-256) et ne sont jamais exposés au frontend.",
             6.95, 5.15, 5.3, 1.3, size=11, color=TEXT_BODY)

    footer(s, 3, "Ranim")

    # ── SLIDE 4 : CHAÎNE STRATÉGIQUE AMONT ───────────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 4, "Chaîne Stratégique", "Comprendre la marque, explorer & planifier", "Agents 1, 2 et 3 : Les fondations de l'intelligence éditoriale")

    cards_data = [
        ("Agent 1", "Business Understanding",
         ["• Entrées : Description d'entreprise, catalogue et liens.",
          "• Sortie Pydantic : brand_profile structuré (ton, cibles démographiques, palette HEX, promesse).",
          "• Réutilisé par l'ensemble des 9 autres agents."], SKY),
        ("Agent 2", "Research Agent (Tool Use)",
         ["• Entrées : brand_profile + objectif de campagne.",
          "• Tool : Outil de recherche web en temps réel.",
          "• Sortie : research_report avec sources vérifiées, tendances du moment et opportunités sectorielles."], LAVENDER),
        ("Agent 3", "Strategy (Planning Pattern)",
         ["• Entrées : Profil de marque + Veille + Mémoire.",
          "• Décomposition : Répartition 50% éducatif, 30% promotionnel, 20% interactif.",
          "• Sortie : content_plan avec calendrier précis et formats."], MINT)
    ]
    for i, (num, tit, corps, col) in enumerate(cards_data):
        cx = 0.8 + i * 3.95
        card(s, cx, 2.1, 3.75, 4.6, num, tit, corps, accent=col)

    footer(s, 4, "Ranim")

    # ── SLIDE 5 : CRÉATION MULTIMODALE & FORMATS ──────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 5, "Création Multimodale", "Texte, visuels & optimisation pour Instagram et Facebook", "Agents 4, 5 et 6 : Production du contenu selon les standards des plateformes")

    # Colonne gauche : 3 Agents
    ag_data = [
        ("Agent 4 : Content Generation (Ranim)", "Prompts few-shot contraints par Pydantic. Rédige accroche (hook), caption, et variantes adaptées.", SKY),
        ("Agent 5 : Visual Generation (Emna)", "Prompt crafting respectant la charte visuelle. Génère et calibre aux ratios 1:1 (carré) et 4:5 (vertical).", CORAL),
        ("Agent 6 : SEO & Optimization (Ranim)", "Analyse sémantique, sélection de hashtags de niche/volume, et respect des limites de caractères Meta.", MINT),
    ]
    for i, (tit, txt, col) in enumerate(ag_data):
        yy = 2.1 + i * 1.55
        add_box(s, 0.8, yy, 6.8, 1.4, fill=SURFACE, border=BORDER, rounded=True)
        add_text(s, tit, 1.0, yy + 0.15, 6.4, 0.3, size=12.5, color=col, bold=True)
        add_text(s, txt, 1.0, yy + 0.5, 6.4, 0.8, size=11, color=TEXT_BODY)

    # Colonne droite : Mockup visuel
    add_box(s, 8.0, 2.1, 4.5, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Rendu du Post Réaliste", 8.2, 2.3, 2.5, SKY, SKY_SOFT)
    add_box(s, 8.3, 2.75, 3.9, 1.8, fill=SKY_SOFT, border=BORDER, rounded=True)
    add_text(s, "🖼️ Visuel Produit (Format 1:1)\nCouleurs : #2D6A4F & #D8F3DC", 8.3, 3.3, 3.9, 0.6, size=11, color=SKY, bold=True, align=PP_ALIGN.CENTER)
    
    add_text(s, "🌿 Découvrez notre nouvelle gamme bio pour réveiller l'éclat de votre peau dès la première semaine ! ✨\n\n👉 Lien en bio pour commander !",
             8.3, 4.7, 3.9, 1.1, size=10, color=TEXT_BODY)
    add_text(s, "#SoinsBio #SkincareRoutine #GreenCosmetics #Beaute", 8.3, 5.9, 3.9, 0.4, size=9.5, color=SKY, bold=True)

    footer(s, 5, "Emna & Ranim")

    # ── SLIDE 6 : PATRON REFLECTION & QUALITÉ ─────────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 6, "Patron Reflection", "Agent 7 : Contrôle qualité & boucle de réécriture", "Évaluer et corriger de façon autonome avant de soumettre à l'humain")

    # Grille de contrôle
    add_box(s, 0.8, 2.1, 5.6, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Audit Automatisé", 1.0, 2.3, 2.0, AMBER, AMBER_SOFT)
    add_text(s, "Grille d'Évaluation Multicritère", 1.0, 2.75, 5.2, 0.35, size=15, color=TEXT_MAIN, bold=True)
    crit = [
        ("✓ Cohérence Charte de Marque", "Respect du ton, persona et palette graphique"),
        ("✓ Rigueur Factuelle", "Détection et élimination des hallucinations produit"),
        ("✓ Politiques Publicitaires Meta", "Vérification des clauses de conformité Instagram/FB"),
        ("✓ Harmonie Texte / Image", "Cohérence sémantique entre légende et visuel")
    ]
    for i, (tit, sou) in enumerate(crit):
        cy = 3.25 + i * 0.8
        add_text(s, tit, 1.0, cy, 5.2, 0.25, size=11.5, color=TEXT_MAIN, bold=True)
        add_text(s, sou, 1.0, cy + 0.25, 5.2, 0.3, size=10, color=TEXT_MUTED)

    # Boucle de décision
    add_box(s, 6.8, 2.1, 5.7, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Décision Binaire", 7.0, 2.3, 2.0, LAVENDER, LAV_SOFT)
    add_text(s, "Si decision == 'revise'", 7.0, 2.75, 5.3, 0.35, size=15, color=CORAL, bold=True)
    add_text(s, "L'Agent 7 génère un quality_report listant les anomalies et des consignes correctives ciblées vers l'Agent 4 (texte) ou l'Agent 5 (image).",
             7.0, 3.25, 5.3, 0.8, size=11.5, color=TEXT_BODY)
    
    add_box(s, 7.0, 4.25, 5.3, 1.9, fill=AMBER_SOFT, border=BORDER, rounded=True)
    add_text(s, "🛡️ Garde-Fou & Limite de Boucle", 7.2, 4.4, 4.9, 0.25, size=12, color=AMBER, bold=True)
    add_text(s, "La boucle de correction récursive est strictement plafonnée à 2 itérations maximum pour éviter toute boucle infinie et surcoût LLM. En cas d'échec répété, le post est escaladé à l'humain avec le rapport d'audit.",
             7.2, 4.75, 4.9, 1.2, size=10.5, color=TEXT_BODY)

    footer(s, 6, "Emna")

    # ── SLIDE 7 : ORCHESTRATION & HITL ────────────────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 7, "Orchestration & HITL", "LangGraph & Validation Humaine Incontournable", "Aucune publication n'est envoyée sans certification d'un utilisateur autorisé")

    # Orchestrateur
    add_box(s, 0.8, 2.1, 5.6, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Agent 0 : Chef d'Orchestre", 1.0, 2.3, 2.8, SKY, SKY_SOFT)
    add_text(s, "StateGraph & Persistance PostgreSQL", 1.0, 2.75, 5.2, 0.35, size=15, color=TEXT_MAIN, bold=True)
    add_text(s, "• Graphe d'états orienté : Gestion des transitions linéaires et boucles conditionnelles.\n\n• PostgresCheckpointer : Sérialisation complète de l'état partagé en base à chaque étape.\n\n• Interruption native : Le graphe se met en pause avec interrupt() et attend la décision humaine sans consommer de ressources.",
             1.0, 3.3, 5.2, 3.2, size=12, color=TEXT_BODY)

    # 4 Choix HITL
    add_box(s, 6.8, 2.1, 5.7, 4.6, fill=SURFACE, border=BORDER, rounded=True)
    pill(s, "Human-in-the-Loop", 7.0, 2.3, 2.2, MINT, MINT_SOFT)
    add_text(s, "Les 4 Décisions Humaines Possibles", 7.0, 2.75, 5.3, 0.35, size=15, color=TEXT_MAIN, bold=True)

    decisions = [
        ("APPROVE", "Transfert immédiat au Publishing Agent.", MINT, MINT_SOFT),
        ("EDIT", "Modification manuelle du post. Re-validation requise.", SKY, SKY_SOFT),
        ("REQUEST REVISION", "Consigne humaine retournée aux agents créatifs.", AMBER, AMBER_SOFT),
        ("REJECT", "Refus définitif. Post archivé sans publication.", CORAL, CORAL_SOFT)
    ]
    for i, (tit, des, col, soft) in enumerate(decisions):
        dy = 3.25 + i * 0.72
        add_box(s, 7.0, dy, 5.3, 0.6, fill=soft, border=col, rounded=True)
        add_text(s, tit, 7.15, dy + 0.12, 1.8, 0.3, size=10, color=col, bold=True)
        add_text(s, des, 8.9, dy + 0.12, 3.3, 0.35, size=9.5, color=TEXT_BODY)

    add_text(s, "⚠️ Règle de sécurité : Toute modification post-approbation invalide l'approbation précédente.",
             7.0, 6.25, 5.3, 0.3, size=9.5, color=CORAL, bold=True)

    footer(s, 7, "Emna & Ranim")

    # ── SLIDE 8 : PUBLICATION, MESURE & MÉMOIRE ──────────────────────────────
    s = prs.slides.add_slide(prs.slide_layouts[6]); set_bg(s)
    header(s, 8, "Boucle Fermée", "Publication, Analytics & Mémoire Vectorielle", "Agents 8, 9 et 10 : Capitaliser sur chaque résultat pour perfectionner les futures stratégies")

    # 3 cartes
    col_data = [
        ("Agent 8", "Publishing Agent",
         ["• Planification asynchrone Celery + Redis.",
          "• Publication officielle via Meta Graph API.",
          "• Gestion d'erreurs et suivi distinct Instagram / FB."], SKY),
        ("Agent 9", "Analytics Agent",
         ["• Tâche de fond de récupération des KPIs Meta.",
          "• Portée, impressions, interactions, clics et partages.",
          "• Rapports d'analyse par campagne et plateforme."], LAVENDER),
        ("Agent 10", "Learning Agent (pgvector)",
         ["• Corrèle les succès marketing réels.",
          "• Génère des embeddings vectoriels dans brand_memories.",
          "• Enrichit l'Agent 3 lors des campagnes suivantes."], MINT)
    ]
    for i, (num, tit, corps, col) in enumerate(col_data):
        cx = 0.8 + i * 3.95
        card(s, cx, 2.1, 3.75, 3.4, num, tit, corps, accent=col)

    # Récapitulatif 6 Patrons
    add_box(s, 0.8, 5.7, 11.65, 1.1, fill=SURFACE_ALT, border=BORDER, rounded=True)
    add_text(s, "RÉCAPITULATIF ACADÉMIQUE : LES 6 PATRONS AGENTIQUES DU PROJET", 1.0, 5.85, 11.2, 0.25, size=10.5, color=SKY, bold=True)
    add_text(s, "1. Planning (Agent 3)   •   2. Tool Use (Agents 2, 5, 8)   •   3. Reflection (Agent 7)   •   4. Multi-Agent (LangGraph)   •   5. HITL   •   6. Memory (pgvector)",
             1.0, 6.2, 11.2, 0.4, size=11.5, color=TEXT_MAIN, bold=True)

    footer(s, 8, "Emna")

    # Sauvegarde
    out_path = r"c:\Users\dell\agentic-social-media\Agentic_AI_Social_Media_Management_Light.pptx"
    try:
        prs.save(out_path)
        print(f"Presentation sauvegardee avec succes : {out_path}")
    except PermissionError:
        out_path_alt = r"c:\Users\dell\agentic-social-media\Agentic_AI_Social_Media_Presentation.pptx"
        prs.save(out_path_alt)
        print(f"Presentation sauvegardee sous nom alternatif : {out_path_alt}")

if __name__ == "__main__":
    build_presentation()
