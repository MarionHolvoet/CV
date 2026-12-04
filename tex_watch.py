"""
tex_watch.py  —  Watch CV_Marion_Holvoet.tex and regenerate index.html on every save.

Usage:
    python tex_watch.py            # watch and regenerate on change
    python tex_watch.py --once     # regenerate once and exit
    python tex_watch.py --translate        # auto-translate missing FR entries, then regenerate
    python tex_watch.py --translate-force  # retranslate everything, then regenerate

Requires: watchdog
    pip install watchdog
For translation (free, no API key required):
    pip install deep-translator
"""


import re
import sys
if hasattr(sys.stdout, 'reconfigure'):
  try:
    sys.stdout.reconfigure(encoding='utf-8')
  except Exception:
    pass
import time
import textwrap
from pathlib import Path

TEX_FILE  = Path(__file__).parent / "CV_Marion_Holvoet.tex"
HTML_FILE = Path(__file__).parent / "index.html"

# ─── TeX → plain-text helpers ────────────────────────────────────────────────

def tex_to_html_inline(s: str) -> str:
    """Convert inline TeX markup to HTML."""
    # Strip TeX line comments (% ... end-of-line), but not escaped \%
    s = re.sub(r"(?<!\\)%[^\n]*", "", s)
    s = s.replace("\\&", "\x00AMP\x00")   # protect TeX \& with a placeholder
    s = s.replace("&", "&amp;")            # escape any bare &
    s = s.replace("\x00AMP\x00", "&amp;")  # restore placeholder as &amp;
    s = s.replace("\\textregistered{}", "®")
    s = s.replace("\\textregistered",   "®")
    s = s.replace("\\textsuperscript{2}", "<sup>2</sup>")
    s = re.sub(r"\\textsuperscript\{([^}]*)\}", r"<sup>\1</sup>", s)
    s = re.sub(r"\\textbf\{([^}]*)\}",   r"<b>\1</b>",   s)
    s = re.sub(r"\\textit\{([^}]*)\}",   r"<i>\1</i>",   s)
    s = re.sub(r"\\emph\{([^}]*)\}",     r"<i>\1</i>",   s)
    s = re.sub(r"\\bfseries\s*",         "",              s)
    s = re.sub(r"\\color\{[^}]+\}\s*",   "",              s)
    s = re.sub(r"\\small\s*",            "",              s)
    s = re.sub(r"\{([^{}]*)\}",          r"\1",           s)  # strip remaining braces
    s = re.sub(r"[{}]",                  "",              s)  # strip any leftover stray braces
    s = s.replace("\\ ", " ")
    s = s.replace("\\,", "\u202f")   # narrow no-break space
    s = s.replace("\\;", " ")
    s = s.replace("\\!", "")
    s = s.replace("---", "—")   # em dash first: "--" would otherwise eat its first two hyphens
    s = s.replace("--", "–")
    s = s.replace("~", "\u00a0")
    # Strip leftover lone backslash commands
    s = re.sub(r"\\[a-zA-Z]+\*?\s*", "", s)
    s = s.strip()
    return s

def strip_tex(s: str) -> str:
    """Strip all TeX markup, returning plain text."""
    return tex_to_html_inline(s)

# ─── Brace-aware argument extractor ──────────────────────────────────────────

def extract_args(text: str, n: int) -> tuple[list[str], str]:
    """
    Given text starting just after a macro name, extract n brace-delimited
    arguments. Returns (list_of_args, remaining_text).
    """
    args = []
    pos = 0
    for _ in range(n):
        # skip whitespace / newlines before '{'
        while pos < len(text) and text[pos] in " \t\n\r%":
            if text[pos] == "%":
                while pos < len(text) and text[pos] != "\n":
                    pos += 1
            else:
                pos += 1
        if pos >= len(text) or text[pos] != "{":
            args.append("")
            continue
        pos += 1  # skip opening '{'
        # Skip a TeX line comment immediately after '{' (e.g. '{%\n  content…')
        if pos < len(text) and text[pos] == "%":
            while pos < len(text) and text[pos] != "\n":
                pos += 1
            if pos < len(text):
                pos += 1  # consume the newline
        depth = 1
        start = pos
        while pos < len(text) and depth > 0:
            if text[pos] == "{":
                depth += 1
            elif text[pos] == "}":
                depth -= 1
            pos += 1
        args.append(text[start:pos - 1])
    return args, text[pos:]

# ─── TeX body parser ─────────────────────────────────────────────────────────

def parse_tex(tex_path: Path) -> dict:
    """
    Parse the CV TeX file and return a structured dict with all content.
    """
    src = tex_path.read_text(encoding="utf-8")

    # Work only inside \begin{document}...\end{document}
    doc_match = re.search(r"\\begin\{document\}(.*?)\\end\{document\}", src, re.DOTALL)
    if not doc_match:
        raise ValueError("Could not find \\begin{document}")
    body = doc_match.group(1)

    # ── Header ───────────────────────────────────────────────────────────────
    name_m    = re.search(r"\\bfseries\\color\{white\}\s*([^\}\\]+)", body)
    subtitle_m = re.search(r"\\Large\\color\{[^}]+\}\s*((?:[^\}\\]|\\.)*)", body)
    name     = name_m.group(1).strip()    if name_m    else "Marion Holvoet"
    subtitle = subtitle_m.group(1).strip() if subtitle_m else ""
    subtitle = subtitle.replace("\\textbar", "|").replace("\\ ", " ").replace("\\&", "&").strip()
    subtitle = re.sub(r"  +", " ", subtitle)

    # ── Split into LEFT / RIGHT columns ──────────────────────────────────────
    switch_pos = body.find("\\switchcolumn")
    end_pos    = body.find("\\end{paracol}")
    left_body  = body[:switch_pos]   if switch_pos != -1 else ""
    right_body = body[switch_pos:end_pos] if switch_pos != -1 else ""

    # ── Parse left column sections ───────────────────────────────────────────
    left_sections = _parse_left(left_body)

    # ── Parse right column sections ──────────────────────────────────────────
    right_sections = _parse_right(right_body)

    # ── Other / footer ───────────────────────────────────────────────────────
    nationalities_m = re.search(r"\\textbf\{Nationalities:\}\s*([^\\\n.]+)", body)
    permits_m       = re.search(r"\\textbf\{Permits:\}\s*([^\\\n.]+)", body)
    nationalities = nationalities_m.group(1).strip() if nationalities_m else ""
    permits       = permits_m.group(1).strip()       if permits_m       else ""

    hobbies_m = re.search(r"\\rsection\{Hobbies\}.*?\{\\small\\color\{dark\}\s*(.*?)\}", body, re.DOTALL)
    hobbies   = hobbies_m.group(1).strip() if hobbies_m else ""
    # Convert \enskip\textperiodcentered\enskip  →  ·
    hobbies   = re.sub(r"\\enskip\\textperiodcentered\\enskip", " · ", hobbies)
    hobbies   = strip_tex(hobbies)

    return {
        "name":         name.strip(),
        "subtitle":     subtitle.strip(),
        "left":         left_sections,
        "right":        right_sections,
        "hobbies":      hobbies,
        "nationalities": nationalities,
        "permits":      permits,
    }


def _parse_cert_macro(text: str, macro: str, n_args: int = 3) -> list[dict]:
    """Collect \\<macro>{title}{issuer / type}{date}[{\\item ...}] entries (additional certifications)."""
    entries = []
    for m in re.finditer(r"\\" + macro + r"(?![a-zA-Z])", text):
        args, _ = extract_args(text[m.end():], n_args)
        sub = re.sub(r"\\\\(\[[^\]]*\])?", "<br/>", args[1])   # TeX line breaks
        items = re.findall(r"\\item\s+(.*?)(?=\\item|$)", args[3], re.DOTALL) if n_args > 3 else []
        entries.append({
            "title": strip_tex(args[0]),
            "sub":   strip_tex(sub),
            "date":  strip_tex(args[2]),
            "items": [strip_tex(i.strip()) for i in items if i.strip()],
        })
    return entries


def _parse_left(text: str) -> dict:
    """Parse left-column sections from TeX snippet."""
    result = {
        "profile":       "",
        "contact":       [],   # list of (icon_hint, display, href_or_None)
        "languages":     [],   # list of (name, level)
        "certs":         [],   # list of {title, sub, date, items} from \lcertitem
        "skills":        [],   # list of str
        "traits":        [],   # list of str
    }

    # Profile text
    m = re.search(r"\\lsection\{Profile\}(.*?)\\lsection\{Contact\}", text, re.DOTALL)
    if m:
        raw = re.sub(r"\{\\small\\color\{dark\}\s*", "", m.group(1))
        raw = re.sub(r"\}", "", raw, count=1)
        # Convert \par into a paragraph break placeholder before stripping TeX
        raw = re.sub(r"\\par\\vspace\{[^}]+\}\s*", "\x00PAR\x00", raw)
        raw = re.sub(r"\\par\b\s*", "\x00PAR\x00", raw)
        # Collapse plain newlines to spaces (within a paragraph), then restore breaks
        paragraphs = raw.split("\x00PAR\x00")
        paragraphs = [strip_tex(p).replace("\n", " ").strip() for p in paragraphs]
        paragraphs = [p for p in paragraphs if p]
        result["profile"] = "<br/><br/>".join(paragraphs)

    # Contact items — phone, email, linkedin
    phone_m = re.search(r"\\faPhone\\\s*(.*?)\}?\\par", text)
    if phone_m:
        result["contact"].append(("phone", strip_tex(phone_m.group(1)).strip("}"), None))

    for href_m in re.finditer(r"\\href\{([^}]+)\}\{([^}]+)\}", text):
        url   = href_m.group(1)
        label = strip_tex(href_m.group(2))
        if "mailto" in url:
            result["contact"].append(("email", label, url))
        else:
            result["contact"].append(("linkedin", label, url))

    # Location and work permit lines (plain text, no link)
    for macro, hint in (("faMapMarker", "location"), ("faIdCard", "permit")):
        m = re.search(r"\\" + macro + r"\*?\\\s*(.*?)\}\\par", text)
        if m:
            result["contact"].append((hint, strip_tex(m.group(1)).strip(), None))

    # Languages
    for m in re.finditer(r"\\langitem\{([^}]+)\}\{([^}]+)\}", text):
        result["languages"].append((m.group(1).strip(), m.group(2).strip()))

    # Certifications sidebar: every entry is a \lcertitem (links: CERT_URLS / CERT_SUB_URLS)
    result["certs"] = _parse_cert_macro(text, "lcertitem")

    # Skills
    skills_start = text.find("\\lsection{Key Skills}")
    skills_end   = text.find("\\lsection{Personal Traits}")
    if skills_start != -1 and skills_end != -1:
        skills_block = text[skills_start:skills_end]
        result["skills"] = [strip_tex(m.group(1)) for m in re.finditer(r"\\skillitem\{([^}]+)\}", skills_block)]

    # Traits
    traits_start = text.find("\\lsection{Personal Traits}")
    if traits_start != -1:
        traits_block = text[traits_start:]
        result["traits"] = [strip_tex(m.group(1)) for m in re.finditer(r"\\skillitem\{([^}]+)\}", traits_block)]

    return result


def _parse_right(text: str) -> dict:
    """Parse right-column sections from TeX snippet."""
    result = {
        "experience":    [],   # list of exp dicts
        "education":     [],   # list of edu dicts
        "certs":         [],   # list of {title, sub, date, items} from \certentry
    }

    # Experience entries
    pos = 0
    while True:
        m = re.search(r"\\expentry", text[pos:])
        if not m:
            break
        pos += m.start() + len("\\expentry")
        args, text_after = extract_args(text[pos:], 4)
        pos += len(text[pos:]) - len(text_after)
        title   = strip_tex(args[0])
        company_raw = args[1].replace("\\,|\\,", " | ").replace("\\,", "\u202f")
        company = strip_tex(company_raw)
        dates   = strip_tex(args[2])
        items   = [strip_tex(i.strip()) for i in re.findall(r"\\item\s+(.*?)(?=\\item|$)", args[3], re.DOTALL)]
        items   = [i for i in items if i]
        result["experience"].append({"title": title, "company": company, "dates": dates, "items": items})

    # Education entries
    pos = 0
    while True:
        m = re.search(r"\\eduentry", text[pos:])
        if not m:
            break
        pos += m.start() + len("\\eduentry")
        args, text_after = extract_args(text[pos:], 4)
        pos += len(text[pos:]) - len(text_after)
        degree  = strip_tex(args[0])
        inst    = strip_tex(args[1].replace("\\,", "\u202f"))
        year    = strip_tex(args[2])
        desc    = strip_tex(args[3])
        result["education"].append({"degree": degree, "institution": inst, "year": year, "desc": desc})

    # Certifications (right column): every entry is a \certentry
    result["certs"] = _parse_cert_macro(text, "certentry", 4)

    return result


def exp_fr_keys(experience: list[dict]) -> list[str]:
    """Key of each experience entry's French bullets in FR["exp_items_fr"] (and FR["fr_src"]).
    Shared by render_html and scripts/auto_translate.py so both pair the same lists."""
    keys, n_ottobock = [], 0
    for exp in experience:
        name = exp["company"].split(" | ")[0].strip()
        if "Ottobock" in name:
            n_ottobock += 1
            keys.append(f"Ottobock_{n_ottobock}")
        elif "Inria" in name or "INRIA" in name or "LIRMM" in name:
            keys.append("Inria")
        else:
            keys.append(name)
    return keys

# ─── Company / institution URL map ───────────────────────────────────────────

COMPANY_URLS = {
    "Metrolab Technology SA": "https://www.metrolab.com",
    "Spacetek Technology AG":  "https://www.spacetek.ch",
    "Ottobock":                "https://www.ottobock.com",
    "Inria":                   "https://www.inria.fr",
    "LIRMM":                   "https://www.lirmm.fr",
    "Montpellier University":  "https://www.umontpellier.fr",
}

# Public address of the deployed page (canonical URL and Open Graph og:url)
SITE_URL = "https://marionholvoet.github.io/CV/"

# Certification links (\lcertitem / \certentry), keyed by title: the credential itself
_ISAQB_CERT = "https://certificates.future-network-cert.com/56605bf8-3f87-4795-b6a8-a35f88ad6722#acc.14ITxLiW"
CERT_URLS = {
    "iSAQB® CPSA-F": _ISAQB_CERT,
    "iSAQB® Certified Professional for Software Architecture": _ISAQB_CERT,
    "Negotiation Fundamentals": "https://certificates.insead.edu/4696f5c6-5ea6-468b-b1f7-b464df30713d#acc.4ZvbnVOj",
}
# ... and the page describing the certification, linked from the sub-line, keyed by title
_ISAQB_LEVEL = "https://www.isaqb.org/certifications/cpsa-certifications/cpsa-foundation-level/"
CERT_SUB_URLS = {
    "iSAQB® CPSA-F": _ISAQB_LEVEL,
    "iSAQB® Certified Professional for Software Architecture": _ISAQB_LEVEL,
}

def company_html(raw: str) -> str:
    """Wrap known company/institution names in links."""
    for name, url in COMPANY_URLS.items():
        if name in raw:
            raw = raw.replace(name, f'<a href="{url}" target="_blank" rel="noopener">{name}</a>')
    return raw

# ─── French translations (static) ────────────────────────────────────────────
# These are stable — update here if you rename sections or add new content.

FR = {
    # header
    "subtitle": "Ingénieure logiciel &nbsp;|&nbsp; Architecture &amp; systèmes MedTech",
    # left column section titles
    "Profile":        "Profil",
    "Contact":        "Contact",
    "Languages":      "Langues",
    "Certifications": "Certifications",
    "Key Skills":     "Compétences clés",
    "Personal Traits":"Qualités personnelles",
    # profile paragraph (hand-maintained; French spaces before ":" and ";" are added by render_html)
    "profile": (
        "Ingénieure logiciel forte d'une expérience industrielle acquise depuis 2020, principalement "
        "en C++ et en Linux embarqué, de la R&amp;D de prothèses chez un fabricant de dispositifs "
        "médicaux aux instruments de mesure. A dirigé la préparation d'un produit au règlement européen "
        "sur la cyberrésilience (CRA) : SBOM, triage des vulnérabilités, mises à jour signées. Master en "
        "ingénierie des dispositifs médicaux ; certifiée iSAQB&nbsp;CPSA-F en architecture logicielle ; "
        "anglais et français langues maternelles. Expérimentée dans le pilotage d'agents IA de "
        "développement sous contrôle humain : décisions de conception, revues de code multi-agents, "
        "validation sur cible et approbation des versions."
    ),
    # language names / levels
    "English": "Anglais",  "French": "Français",  "German": "Allemand",
    "Native (bilingual)": "Langue maternelle (bilingue)",
    "Basic (A2)":         "Notions (A2)",
    # skills / traits (order-matched to EN list; FR["fr_src"] records the English each one translates)
    "skills_fr": [
        "C++ | Go | Python | POO",
        "Architecture logicielle | arc42",
        "Conception système | UML",
        "Linux embarqué",
        "CMake | Git | Docker",
        "Yocto | RAUC | Mender",
        "API REST | HTTPS",
        "SCPI | VXI-11",
        "GoogleTest | Pytest | CI/CD",
        "Analyse statique | Sanitizers | Couverture de code",
        "SBOM | CycloneDX | CRA",
        "Qt | Svelte | HDF5",
    ],
    "traits_fr": [
        "Esprit positif",
        "Orientée solutions",
        "Autonome et travailleuse",
        "Communication claire",
        "Facilité d'apprentissage",
        "Axée sur la qualité",
        "Esprit d'équipe",
    ],
    # right column: experience titles (EN → FR)
    "exp_titles": {
        "Software Engineer":          "Ingénieure logiciel",
        "Research Engineer":          "Ingénieure de recherche",
        "Software Engineering Intern":"Stagiaire en ingénierie logicielle",
        "Research Intern":            "Stagiaire de recherche",
    },
    # experience company locations
    "Switzerland": "Suisse",
    "Germany":     "Allemagne",
    # experience dates (EN → FR)
    "exp_dates": {
        "October 2023 – Present":         "Octobre 2023 – aujourd'hui",
        "April 2021 – September 2023":    "Avril 2021 – septembre 2023",
        "September 2020 – March 2021":    "Septembre 2020 – mars 2021",
        "February – August 2020":         "Février – août 2020",
        "April – July 2019":              "Avril – juillet 2019",
    },
    # experience bullet translations (keyed by EN text, trimmed)
    "exp_bullets": {
        "Architecture & System Design:": "Architecture &amp; Conception Système :",
        "Embedded & Backend Development:": "Développement Embarqué &amp; Backend :",
        "Cross-Platform Systems:": "Systèmes Multi-Plateformes :",
        "Tooling & Practices:": "Outils &amp; Pratiques :",
    },
    # full bullet FR translations (list-index matched per company)
    "exp_items_fr": {
        "Metrolab Technology SA": [
            "Conception et réalisation de la couche de contrôle C++ d'un magnétomètre optique quantique (orchestration des mesures, politiques de sécurité laser, API REST/SSE, découverte de services Avahi, programmation concurrente sans verrou) et de son architecture de test indépendante du matériel (émulation déterministe du micrologiciel, tests de bout en bout, CI/CD).",
            "Développement de la plateforme Linux embarquée (Yocto) d'un teslamètre RMN jusqu'à sa première version officielle : mises à jour A/B avec RAUC et rollback ; optimisation des temps de démarrage et d'extinction. Responsable de la décision de mise en production (go/no-go).",
            "Pilotage de la préparation du teslamètre RMN au règlement européen sur la cyberrésilience (Cyber Resilience Act, CRA) : évaluation des risques de cybersécurité, SBOM CycloneDX générés par le build, triage des vulnérabilités, paquets de mise à jour système signés (autorité de certification interne, clé de signature sur jeton matériel) et accès SSH par clé uniquement.",
            "Rédaction de la documentation d'architecture arc42 d'une nouvelle plateforme pour les futurs instruments, avec définition de ses décisions d'architecture, du périmètre du système, des stratégies d'évolutivité et des modèles UML de conception.",
            "Développement d'une application tactile Qt 6 : gestion de la concurrence, politique de verrouillage multi-clients et tests automatisés de toutes les commandes SCPI.",
            "Implémentation de traitements du signal en C++ (Boost, Eigen) ; extension d'une application C++/Qt multiplateforme (Linux, Windows, macOS sur ARM et x86).",
            "Conception de pipelines GitLab CI/CD et d'environnements de build Docker à partir des chaînes d'outils du SDK Yocto ; administration de GitLab.",
        ],
        "Spacetek Technology AG": [
            "Développement de logiciels embarqués en C et C++ (CMake) pour un instrument de mesure scientifique ; création d'images Linux Yocto personnalisées avec mises à jour OTA via Mender.",
            "Implémentation d'API REST en Go sur HTTPS ; gestion d'un lac de données HDF5.",
            "Traitement du signal en temps réel pour des signaux bruités en Python et C++ ; création du SDK de l'instrument.",
            "Réalisation d'interfaces utilisateur en Qt (C++) et Svelte (JavaScript).",
            "Ajout de tests automatisés (GoogleTest, Pytest) ; maintenance des pipelines GitLab CI/CD.",
        ],
        "Ottobock_1": [
            "Développement de la commande en boucle fermée des moteurs de prothèses haut de gamme (C++, Python, Node.js).",
            "Mise en place de l'acquisition de données d'un réseau de capteurs (température, pression et courant via Modbus et I<sup>2</sup>C), avec analyse par apprentissage automatique (machine learning).",
        ],
        "Ottobock_2": [
            "Réalisation d'une interface graphique Python pour une imprimante 3D grand format : calibrage de l'extrusion, surveillance du capteur de pression et commande du moteur pas à pas via Bluetooth vers un microcontrôleur ARM&#8239;M4 (C++).",
        ],
        "Inria": [
            "Développement d'une application pour montre connectée (Tizen) dédiée à l'acquisition de données ; quantification et analyse du tremblement parkinsonien.",
        ],
    },
    # education degree FR
    "edu_degrees_fr": {
        "M.Eng. Biomedical / Medical Device Engineering": "M.Eng. Génie biomédical / Ingénierie des dispositifs médicaux",
        "B.Sc. Electronic Engineering": "Licence en génie électronique",
        "Scientific Baccalaureate":     "Baccalauréat Scientifique",
    },
    "edu_institutions_fr": {
        "Montpellier University": "Université de Montpellier",
    },
    "edu_descs_fr": {
        "M.Eng. Biomedical / Medical Device Engineering": (
            "Master of Engineering en ingénierie des dispositifs médicaux – Sciences numériques pour la santé. "
            "Spécialisation en ingénierie des dispositifs de santé."
        ),
        "B.Sc. Electronic Engineering": (
            "Licence en génie électronique. Projet de fin d'études : robot araignée piloté par STM32 "
            "(mécanique, électronique et firmware)."
        ),
        "Scientific Baccalaureate": "Spécialité Physique et Chimie.",
    },
    # right column section titles
    "Professional Experience": "Expérience professionnelle",
    "Education":               "Formation",
    # certifications (\lcertitem / \certentry): EN text → FR; EN is kept when absent, so the
    # credential names (iSAQB CPSA-F, Negotiation Fundamentals) stay in English on purpose.
    # Dates are written for the date column; the sidebar puts them after "Obtenue en" in lower case.
    "cert_fr": {
        "INSEAD<br/>Online microcredential": "INSEAD<br/>Microcertification en ligne",
        "INSEAD – Online microcredential":   "INSEAD – Microcertification en ligne",
        "September 2024":                    "Septembre 2024",
        # iSAQB CPSA-F topics (right column)
        "Software architecture fundamentals; role and tasks of the software architect":
            "Fondamentaux de l'architecture logicielle ; rôle et missions de l'architecte logiciel",
        "Architecture requirements and goals, including quality goals":
            "Exigences et objectifs d'architecture, dont les objectifs de qualité",
        "Components, building blocks, interfaces, and dependencies":
            "Composants, briques logicielles, interfaces et dépendances",
        "Cross-cutting concerns and technical concepts":
            "Aspects transverses et concepts techniques",
        "Documentation and communication of architectures":
            "Documentation et communication des architectures",
        "November 2026":                     "Novembre 2026",
        "Core negotiation concepts across theoretical, cognitive, and strategic dimensions":
            "Concepts clés de la négociation : dimensions théoriques, cognitives et stratégiques",
        "Actionable techniques to improve negotiating behavior and outcomes":
            "Techniques concrètes pour améliorer les comportements et les résultats en négociation",
        "Analytical thinking, persuasion, and self-awareness":
            "Esprit d'analyse, persuasion et conscience de soi",
    },
    # hobbies / other
    # contact lines without a link (location, work permit): EN text → FR
    "contact_fr": {
        "France (Geneva area)":                   "France (Grand Genève)",
        "Swiss G permit (cross-border commuter)": "Permis G (frontalier)",
    },
    "hobbies_fr": "Escalade &nbsp;·&nbsp; Randonnée &nbsp;·&nbsp; Parapente &nbsp;·&nbsp; Ski / snowboard &nbsp;·&nbsp; Batterie",
    "Hobbies":    "Loisirs",
    "Other":      "Autres",
    "other_fr": (
        "<b>Nationalités :</b> France, Nouvelle-Zélande, États-Unis d'Amérique.<br/>"
        "<b>Permis :</b> Permis de conduire."
    ),
    # in-app browser banner (PDF button inside LinkedIn and similar apps)
    "banner_fr": ("Pour enregistrer en PDF, ouvrez cette page dans votre navigateur depuis le menu "
                  "&#8943; de l'application, puis touchez de nouveau PDF."),
    "banner_ok_fr": "Compris",
    # Source hashes (scripts/auto_translate.cache_key of the English) of skills_fr, traits_fr
    # and each exp_items_fr list, index-matched. auto_translate keeps a French entry while its
    # hash matches the current English and retranslates it otherwise; after a hand-written
    # French change for a changed English, run `python scripts/auto_translate.py --accept`.
    # tests/test_fr_alignment.py fails when the English changed without its French.
    "fr_src": {
        "skills_fr": [
            "f2e2261d720a0ae1",
            "014ae4e76e2654d8",
            "d1b97f071a302981",
            "12fc0425c7c80511",
            "f18391409aab1fa0",
            "637d6046db6bcb04",
            "2fba28fe726d711d",
            "dce5fd1f212a2524",
            "6256232b3b869663",
            "9edc5b8983d4786b",
            "55a9ae9b23fa23db",
            "fa05a774ca0106f9",
        ],
        "traits_fr": [
            "84c7dac160975aab",
            "a50aba389ca3ff2f",
            "b58bdc54161a20cc",
            "2d451a0bef29cdcd",
            "952348866dcf97ce",
            "76c7d8bba560b5cc",
            "92adccb743df5916",
        ],
        "Metrolab Technology SA": [
            "19b6591fcc6f5237",
            "0311df9a6f13b0dc",
            "e5f23d69a4319f76",
            "7417665c37854b8f",
            "cd2b430be7be3266",
            "e78d328313fed667",
            "6ea9e35377ab0bd0",
        ],
        "Spacetek Technology AG": [
            "fceab484153fce17",
            "5f0acfb4327eda48",
            "251d8d56260e52f0",
            "dee0527add555ad5",
            "20011966b1738136",
        ],
        "Ottobock_1": [
            "53dcc829ad3ef768",
            "6d71e24998c3804c",
        ],
        "Ottobock_2": [
            "d61b88ef3ea14e7a",
        ],
        "Inria": [
            "3ce93f352a3b5a07",
        ],
    },
}

# ─── HTML generation ─────────────────────────────────────────────────────────

def _bi(en: str, fr: str) -> str:
    """Bilingual span pair."""
    return f'<span class="lang-en">{en}</span><span class="lang-fr">{fr}</span>'

def _section_title_left(en: str) -> str:
    fr = FR.get(en, en)
    if en == fr:
        return f'<h2 class="lsection-title">{en}</h2>'
    return f'<h2 class="lsection-title">{_bi(en, fr)}</h2>'

def _section_title_right(en: str) -> str:
    fr = FR.get(en, en)
    if en == fr:
        return f'<h2 class="rsection-title">{en}</h2>'
    return (
        '<div class="rsection-head">'
        '<span class="rsection-bar"></span>'
        f'<h2 class="rsection-title">{_bi(en, fr)}</h2>'
        '</div>'
    )


def html_escape(s: str) -> str:
    """Escape for HTML text and attributes; an existing entity (&amp; from TeX \\&, &nbsp;) is kept."""
    s = re.sub(r"&(?!#?\w+;)", "&amp;", s)
    return s.replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

def safe(s: str) -> str:
    """Escape plain text but preserve already-HTML content."""
    # If it already looks like HTML (has tags), pass through
    if re.search(r"<[a-zA-Z/]", s):
        return s
    return html_escape(s)

def bullet_html(item_en: str, item_fr: str) -> str:
    return (
        f'          <li>\n'
        f'            <span class="lang-en">{item_en}</span>\n'
        f'            <span class="lang-fr">{item_fr}</span>\n'
        f'          </li>'
    )


def tel_href(number: str) -> str:
    """tel: URI for a displayed phone number: the national '(0)' is dropped, only '+' and digits kept."""
    return "tel:" + re.sub(r"[^\d+]", "", number.replace("(0)", ""))


def _french_spacing(text: str) -> str:
    """French typography: no-break space before ':', narrow no-break space before ';', '!' and '?'."""
    text = text.replace(" :", "&nbsp;:")
    return re.sub(r" ([;!?])", r"&#8239;\1", text)


def _finalize(html: str) -> str:
    """Mark each language span with its lang attribute, then apply French spacing to the French
    spans only (they contain no nested span; attributes and URLs have no space before ':')."""
    html = re.sub(r'<span class="lang-(en|fr)">', r'<span class="lang-\1" lang="\1">', html)
    return re.sub(r'(<span class="lang-fr" lang="fr">)(.*?)(</span>)',
                  lambda m: m.group(1) + _french_spacing(m.group(2)) + m.group(3), html, flags=re.DOTALL)


def render_html(data: dict) -> str:
    left  = data["left"]
    right = data["right"]

    # ── Contact icons ─────────────────────────────────────────────────────────
    contact_items = []
    for icon_hint, label, href in left["contact"]:
        icon_cls = "contact-icon contact-icon-sm" if icon_hint == "permit" else "contact-icon"
        if icon_hint == "phone":
            icon = "&#9990;"
            inner = f'<a href="{tel_href(label)}">{safe(label)}</a>'
        elif icon_hint == "email":
            icon = "&#9993;"
            inner = f'<a href="{href}">{safe(label)}</a>'
        elif icon_hint in ("location", "permit"):
            icon = "&#8962;" if icon_hint == "location" else "CH"
            label_fr = FR.get("contact_fr", {}).get(label, label)
            inner = (f'<span class="lang-en">{safe(label)}</span>'
                     f'<span class="lang-fr">{safe(label_fr)}</span>')
        else:
            icon = "in"
            inner = f'<a href="{href}" target="_blank" rel="noopener">{safe(label)}</a>'
        contact_items.append(
            f'        <li>\n'
            f'          <span class="{icon_cls}" aria-hidden="true">{icon}</span>\n'
            f'          {inner}\n'
            f'        </li>'
        )
    contact_html = "\n".join(contact_items)

    # ── Languages ─────────────────────────────────────────────────────────────
    lang_items = []
    for name, level in left["languages"]:
        name_fr  = FR.get(name, name)
        level_fr = FR.get(level, level)
        if name_fr == name:
            name_span = name
        else:
            name_span = _bi(name, name_fr)
        if level_fr == level:
            level_span = level
        else:
            level_span = _bi(level, level_fr)
        lang_items.append(
            f'        <li>\n'
            f'          <span class="lang-name">{name_span}</span>\n'
            f'          <span class="lang-level">{level_span}</span>\n'
            f'        </li>'
        )
    lang_html = "\n".join(lang_items)

    # ── Skills / Traits ───────────────────────────────────────────────────────
    def skill_items_html(items_en, items_fr):
        rows = []
        for i, en in enumerate(items_en):
            fr = items_fr[i] if i < len(items_fr) else en
            bullet = '<span class="skill-bullet" aria-hidden="true">&#9632;</span>'
            if en == fr:
                rows.append(f'        <li>{bullet}{safe(en)}</li>')
            else:
                rows.append(f'        <li>{bullet}{_bi(safe(en), safe(fr))}</li>')
        return "\n".join(rows)

    skills_html = skill_items_html(left["skills"], FR["skills_fr"])
    traits_html = skill_items_html(left["traits"], FR["traits_fr"])

    # ── Cert sidebar (\lcertitem in the TeX) ──────────────────────────────────
    cert_fr = FR.get("cert_fr", {})

    def link(url, inner):
        return f'<a href="{url}" target="_blank" rel="noopener">{inner}</a>' if url else inner

    sidebar_parts = []
    for c in left.get("certs", []):
        sub_url = CERT_SUB_URLS.get(c["title"])
        date_fr = cert_fr.get(c["date"])                     # "Septembre 2024" → "Obtenue en septembre 2024"
        date_fr = date_fr[:1].lower() + date_fr[1:] if date_fr else c["date"]
        sidebar_parts.append(
            f'      <div class="cert-sidebar">\n'
            f'        <h3 class="cert-title">{link(CERT_URLS.get(c["title"]), c["title"])}</h3>\n'
            f'        <div class="cert-sub">\n'
            f'          {link(sub_url, _bi(c["sub"], cert_fr.get(c["sub"], c["sub"])))}\n'
            f'        </div>\n'
            f'        <div class="cert-date">\n'
            f'          <span class="lang-en">Issued: {c["date"]}</span>\n'
            f'          <span class="lang-fr">Obtenue en {date_fr}</span>\n'
            f'        </div>\n'
            f'      </div>'
        )
    cert_sidebar_html = "\n".join(sidebar_parts)

    # ── Experience entries ────────────────────────────────────────────────────
    exp_html_parts = []
    for exp, fr_key in zip(right["experience"], exp_fr_keys(right["experience"])):
        title_en  = exp["title"]
        title_fr  = FR["exp_titles"].get(title_en, title_en)
        dates_en  = exp["dates"]
        dates_fr  = FR["exp_dates"].get(dates_en, dates_en)
        company   = exp["company"]
        fr_bullets = FR["exp_items_fr"].get(fr_key, [])

        # Build bilingual company line
        for en_loc, fr_loc in [("Switzerland", FR["Switzerland"]), ("Germany", FR["Germany"]), ("France", "France")]:
            if en_loc in company:
                company_en = company.replace(en_loc, en_loc)
                company_fr = company.replace(en_loc, fr_loc)
                break
        else:
            company_en = company_fr = company

        company_en_html = company_html(company_en)
        company_fr_html = company_html(company_fr)

        # Bullets
        bullets = []
        for j, item_en in enumerate(exp["items"]):
            # Convert **bold:** patterns
            item_en_html = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", safe(item_en))
            # Handle TeX \textbf already converted to <b>
            item_fr_html = fr_bullets[j] if j < len(fr_bullets) else safe(item_en)
            bullets.append(bullet_html(item_en_html, item_fr_html))

        bullets_str = "\n".join(bullets)
        exp_html_parts.append(textwrap.dedent(f"""\
      <div class="exp-entry">
        <div class="exp-header">
          <h3 class="exp-title">
            {_bi(title_en, title_fr)}
          </h3>
          <span class="exp-dates">
            {_bi(dates_en, dates_fr)}
          </span>
        </div>
        <div class="exp-company">{_bi(company_en_html, company_fr_html)}</div>
        <ul class="exp-desc">
{bullets_str}
        </ul>
      </div>"""))

    exp_html = "\n\n      ".join(exp_html_parts)

    # ── Education entries ─────────────────────────────────────────────────────
    edu_html_parts = []
    for edu in right["education"]:
        degree_en = edu["degree"]
        degree_fr = FR["edu_degrees_fr"].get(degree_en, degree_en)
        inst_en   = edu["institution"]
        inst_parts = inst_en.split("\u202f|\u202f") if "\u202f|\u202f" in inst_en else inst_en.split(" | ")
        inst_name_en = inst_parts[0].strip() if inst_parts else inst_en
        inst_loc     = inst_parts[1].strip() if len(inst_parts) > 1 else ""
        inst_name_fr = FR["edu_institutions_fr"].get(inst_name_en, inst_name_en)
        inst_en_html = f'<a href="{COMPANY_URLS.get(inst_name_en, "#")}" target="_blank" rel="noopener">{inst_name_en}</a>'
        inst_fr_html = f'<a href="{COMPANY_URLS.get(inst_name_en, "#")}" target="_blank" rel="noopener">{inst_name_fr}</a>'
        inst_loc_html = f" &nbsp;|&nbsp; {inst_loc}" if inst_loc else ""
        desc_en = safe(edu["desc"])
        desc_fr = FR["edu_descs_fr"].get(degree_en, desc_en)
        year    = edu["year"]
        edu_html_parts.append(textwrap.dedent(f"""\
      <div class="edu-entry">
        <div class="edu-header">
          <h3 class="edu-degree">
            {_bi(degree_en, degree_fr)}
          </h3>
          <span class="edu-year">{year}</span>
        </div>
        <div class="edu-institution">{_bi(inst_en_html + inst_loc_html, inst_fr_html + inst_loc_html)}</div>
        <div class="edu-desc">
          {_bi(desc_en, desc_fr)}
        </div>
      </div>"""))

    edu_html = "\n\n      ".join(edu_html_parts)

    # ── Cert right column (\certentry in the TeX) ─────────────────────────────
    cert_right_parts = []
    for c in right.get("certs", []):
        items_html = "\n".join(bullet_html(i, cert_fr.get(i, i)) for i in c.get("items", []))
        desc_html = (f'\n        <ul class="cert-right-desc">\n{items_html}\n        </ul>'
                     if items_html else "")
        title_html = link(CERT_URLS.get(c["title"]), _bi(c["title"], cert_fr.get(c["title"], c["title"])))
        sub_html = link(CERT_SUB_URLS.get(c["title"]), _bi(c["sub"], cert_fr.get(c["sub"], c["sub"])))
        cert_right_parts.append(textwrap.dedent(f"""\
      <div class="cert-right-entry">
        <div class="cert-right-header">
          <h3 class="cert-right-title">
            {title_html}
          </h3>
          <span class="cert-right-date">
            {_bi(c["date"], cert_fr.get(c["date"], c["date"]))}
          </span>
        </div>
        <div class="cert-right-sub">
          {sub_html}
        </div>{desc_html}
      </div>"""))
    cert_right_html = "\n\n      ".join(cert_right_parts)

    # ── Hobbies ───────────────────────────────────────────────────────────────
    hobbies_en  = data["hobbies"].replace("·", "&middot;")
    hobbies_fr  = FR["hobbies_fr"]

    # ── Other ─────────────────────────────────────────────────────────────────
    nat = safe(data["nationalities"])
    per = safe(data["permits"])
    other_en = f"<b>Nationalities:</b> {nat}.<br/><b>Permits:</b> {per}."
    other_fr = FR["other_fr"]

    # ── Subtitle ──────────────────────────────────────────────────────────────
    _sub = data["subtitle"]
    subtitle_en = _sub.replace("&", "&amp;").replace("|", "&nbsp;|&nbsp;")
    subtitle_fr = FR["subtitle"]

    # ── Head metadata (search results, link previews, printed PDF file name) ──
    name = data["name"]
    page_title = html_escape(f"{name} – {_sub}")
    profile_text = re.sub(r"<[^>]+>", " ", left["profile"])
    first_sentence = re.match(r"(.*?\.)(?:\s|$)", profile_text + " ")
    description = html_escape(" ".join(((first_sentence.group(1) if first_sentence else profile_text)
                                        + " CV in English and French.").split()))
    initials = "".join(w[0] for w in name.split() if w)
    favicon = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E"
               "%3Ccircle cx='32' cy='32' r='32' fill='%2312343B'/%3E"
               "%3Ctext x='32' y='42' font-family='Helvetica,Arial,sans-serif' font-size='26' "
               f"font-weight='700' fill='%237DC8C2' text-anchor='middle'%3E{initials}%3C/text%3E%3C/svg%3E")
    print_name = "_".join(name.split()) + "_CV"

    # ══════════════════════════════════════════════════════════════════════════
    # Full HTML document
    # ══════════════════════════════════════════════════════════════════════════
    return _finalize(f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{page_title}</title>
  <meta name="description" content="{description}" />
  <link rel="canonical" href="{SITE_URL}" />
  <link rel="icon" href="{favicon}" />
  <meta property="og:type" content="profile" />
  <meta property="og:title" content="{page_title}" />
  <meta property="og:description" content="{description}" />
  <meta property="og:url" content="{SITE_URL}" />
  <meta property="og:locale" content="en_US" />
  <meta property="og:locale:alternate" content="fr_FR" />
  <meta name="twitter:card" content="summary" />
  <style>
    /* ── Reset & Base ──────────────────────────────────────────────── */
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    /* Headings carry the document outline; their look comes from their class */
    h2, h3 {{ font-size: inherit; font-weight: inherit; }}

    body {{
      font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif;
      font-size: 10pt;
      line-height: 1.55;
      color: #1C2B2B;
      background: #fff;
    }}

    /* ── Colour palette ────────────────────────────────────────────── */
    :root {{
      --headerbg:   #12343B;
      --accent:     #0F7F74;
      --accentlight:#7DC8C2;
      --sidebarbg:  #EAF4F3;
      --dark:       #1C2B2B;
      --muted:      #4A6E6A;
    }}

    /* ── Page wrapper (A4-ish) ─────────────────────────────────────── */
    .page {{
      max-width: 850px;
      margin: 0 auto;
      background: #fff;
      box-shadow: 0 2px 20px rgba(0,0,0,0.15);
    }}

    /* ══════════════════════════════════════════════════════════════
       HEADER
    ══════════════════════════════════════════════════════════════ */
    .header {{
      background: var(--headerbg);
      padding: 22px 28px 0 28px;
      position: relative;
    }}

    .header-inner {{
      display: flex;
      align-items: center;
      gap: 18px;
      padding-bottom: 18px;
    }}

    .header-photo {{
      flex-shrink: 0;
      width: 72px;
      height: 72px;
      border-radius: 50%;
      border: 2.5px solid var(--accent);
      object-fit: cover;
      background: var(--accent);
    }}

    .header-photo-placeholder {{
      flex-shrink: 0;
      width: 72px;
      height: 72px;
      border-radius: 50%;
      border: 2.5px solid var(--accent);
      background: var(--accent);
      opacity: 0.4;
    }}

    .header-text h1 {{
      font-size: 26pt;
      font-weight: 700;
      color: #fff;
      letter-spacing: -0.5px;
    }}

    .header-rule {{
      height: 1px;
      width: 140px;
      background: var(--accentlight);
      margin: 6px 0;
    }}

    .header-text .subtitle {{
      font-size: 13pt;
      color: rgba(255,255,255,0.88);
    }}

    .header-accent-strip {{
      height: 5px;
      background: var(--accent);
    }}

    /* ══════════════════════════════════════════════════════════════
       BODY — two columns
    ══════════════════════════════════════════════════════════════ */
    .body {{
      display: flex;
      align-items: stretch;
    }}

    /* ── Left column (33%) ─────────────────────────────────────────── */
    .left-col {{
      width: 33%;
      flex-shrink: 0;
      background: var(--sidebarbg);
      padding: 18px 16px 24px 18px;
    }}

    /* ── Right column (67%) ────────────────────────────────────────── */
    .right-col {{
      flex: 1;
      padding: 18px 24px 24px 20px;
    }}

    /* ══════════════════════════════════════════════════════════════
       SECTION HEADINGS
    ══════════════════════════════════════════════════════════════ */

    .lsection {{
      margin-top: 18px;
      margin-bottom: 6px;
    }}

    .lsection:first-child {{ margin-top: 4px; }}

    .lsection-title {{
      font-size: 7.5pt;
      font-weight: 700;
      color: #0B6B62;   /* darker than --accent (4.35:1): 5.7:1 on the sidebar tint, WCAG AA needs 4.5:1 */
      text-transform: uppercase;
      letter-spacing: 0.06em;
      display: block;
      margin-bottom: 3px;
    }}

    .lsection-rule {{
      height: 0.5px;
      background: var(--accentlight);
    }}

    .rsection {{
      display: flex;
      flex-direction: column;
      margin-top: 20px;
      margin-bottom: 8px;
    }}

    .rsection:first-child {{ margin-top: 4px; }}

    .rsection-head {{
      display: flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 3px;
    }}

    .rsection-bar {{
      width: 4px;
      height: 1.2em;
      background: var(--accent);
      flex-shrink: 0;
    }}

    .rsection-title {{
      font-size: 12pt;
      font-weight: 700;
      color: var(--dark);
    }}

    .rsection-rule {{
      height: 0.7px;
      background: var(--accentlight);
    }}

    /* ══════════════════════════════════════════════════════════════
       LEFT COLUMN CONTENT
    ══════════════════════════════════════════════════════════════ */
    .profile-text {{
      font-size: 8.5pt;
      color: var(--dark);
      margin-top: 5px;
    }}

    .contact-list {{
      list-style: none;
      margin-top: 5px;
    }}

    .contact-list li {{
      font-size: 8.5pt;
      color: var(--dark);
      display: flex;
      align-items: center;
      gap: 6px;
      margin-bottom: 4px;
    }}

    .contact-list a {{
      color: var(--dark);
      text-decoration: none;
    }}

    .contact-list a:hover {{ text-decoration: underline; }}
    .contact-list a {{ overflow-wrap: anywhere; }}   /* long e-mail / URL may wrap on phones */

    .contact-icon {{
      color: var(--accent);
      font-size: 9pt;
      width: 14px;
      text-align: center;
      flex-shrink: 0;
    }}
    .contact-icon-sm {{ font-size: 7pt; }}

    .lang-list {{
      list-style: none;
      margin-top: 5px;
    }}

    .lang-list li {{
      display: flex;
      justify-content: space-between;
      font-size: 8.5pt;
      margin-bottom: 3px;
    }}

    .lang-name {{ font-weight: 700; color: var(--dark); }}
    .lang-level {{ color: var(--muted); }}

    .cert-sidebar {{
      margin-top: 5px;
      font-size: 8.5pt;
    }}

    .cert-sidebar .cert-title {{
      font-weight: 700;
      color: var(--dark);
    }}

    .cert-sidebar .cert-sub {{
      color: var(--muted);
    }}

    .cert-sidebar .cert-date {{
      font-style: italic;
      color: var(--muted);
      margin-top: 4px;
    }}

    .skill-list {{
      list-style: none;
      margin-top: 5px;
    }}

    .skill-list li {{
      font-size: 8.5pt;
      color: var(--dark);
      display: flex;
      align-items: baseline;
      gap: 6px;
      margin-bottom: 2px;
    }}

    .skill-bullet {{
      color: var(--accent);
      font-size: 7pt;
      flex-shrink: 0;
    }}

    /* ══════════════════════════════════════════════════════════════
       RIGHT COLUMN CONTENT
    ══════════════════════════════════════════════════════════════ */

    .exp-entry {{
      margin-bottom: 14px;
    }}

    .exp-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 4px;
    }}

    .exp-title {{
      font-weight: 700;
      color: var(--accent);
      font-size: 10pt;
    }}

    .exp-dates {{
      font-size: 8.5pt;
      color: var(--muted);
      font-style: italic;
      white-space: nowrap;
    }}

    .exp-company {{
      font-size: 9pt;
      font-weight: 700;
      color: var(--dark);
      margin-bottom: 5px;
    }}

    .exp-desc {{
      list-style: disc;
      padding-left: 1.4em;
      margin-top: 4px;
    }}

    .exp-desc li {{
      font-size: 8.5pt;
      color: var(--dark);
      margin-bottom: 3px;
    }}

    .edu-entry {{
      margin-bottom: 14px;
    }}

    .edu-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 4px;
    }}

    .edu-degree {{
      font-weight: 700;
      color: var(--dark);
      font-size: 10pt;
    }}

    .edu-year {{
      font-size: 8.5pt;
      color: var(--muted);
      font-style: italic;
      white-space: nowrap;
    }}

    .edu-institution {{
      font-size: 8.5pt;
      color: var(--muted);
      margin-bottom: 3px;
    }}

    .edu-desc {{
      font-size: 8.5pt;
      color: var(--dark);
    }}

    .cert-right-entry {{
      margin-bottom: 14px;
    }}

    .cert-right-header {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
      flex-wrap: wrap;
      gap: 4px;
    }}

    .cert-right-title {{
      font-weight: 700;
      color: var(--accent);
      font-size: 10pt;
    }}

    .cert-right-date {{
      font-size: 8.5pt;
      color: var(--muted);
      font-style: italic;
      white-space: nowrap;
    }}

    .cert-right-sub {{
      font-size: 9pt;
      font-weight: 700;
      color: var(--dark);
      margin-bottom: 5px;
    }}

    .cert-right-desc {{
      list-style: disc;
      padding-left: 1.4em;
      margin-top: 4px;
    }}

    .cert-right-desc li {{
      font-size: 8.5pt;
      color: var(--dark);
      margin-bottom: 3px;
    }}

    .small-text {{
      font-size: 8.5pt;
      color: var(--dark);
    }}

    .small-text b {{ color: var(--dark); }}

    /* ── Language toggle ───────────────────────────────────────────── */
    .lang-toggle {{
      position: absolute;
      top: 14px;
      right: 20px;
      display: flex;
      gap: 8px;
    }}
    #lang-btn, #pdf-btn {{
      background: transparent;
      border: 1.5px solid var(--accentlight);
      color: var(--accentlight);
      padding: 4px 12px;
      border-radius: 4px;
      font-size: 8.5pt;
      font-weight: 700;
      cursor: pointer;
      letter-spacing: 0.08em;
      font-family: inherit;
    }}
    #lang-btn:hover, #pdf-btn:hover {{ background: rgba(125,200,194,0.18); }}
    /* One attribute on <html> selects the language (set by setLang below) */
    html[lang="fr"] .lang-en, html:not([lang="fr"]) .lang-fr {{ display: none; }}

    /* ── Company / school / certification links ─────────────────────── */
    .exp-company a, .edu-institution a,
    .cert-title a, .cert-sub a, .cert-right-title a, .cert-right-sub a {{
      color: inherit;
      text-decoration: none;
      border-bottom: 1px dotted var(--muted);
    }}
    .exp-company a:hover, .edu-institution a:hover,
    .cert-title a:hover, .cert-sub a:hover, .cert-right-title a:hover, .cert-right-sub a:hover {{
      color: var(--accent);
      border-bottom-color: var(--accent);
    }}

    /* ── Phones: one column (screen only; the printed layout is unchanged) ── */
    @media screen and (max-width: 640px) {{
      .header {{ padding: 52px 16px 0 16px; }}
      .header-text h1 {{ font-size: 20pt; }}
      .header-text .subtitle {{ font-size: 11pt; }}
      .body {{ flex-direction: column; }}
      .left-col {{ width: auto; }}
      .left-col, .right-col {{ padding: 16px; }}
      .profile-text, .contact-list li, .lang-list li, .cert-sidebar, .skill-list li,
      .exp-dates, .exp-desc li, .edu-year, .edu-institution, .edu-desc,
      .cert-right-date, .cert-right-desc li, .small-text {{ font-size: 10pt; }}
    }}

    /* ── Print styles ───────────────────────────────────────────────── */
    @page {{ size: A4; margin: 1.2cm; }}
    @media print {{
      body {{ background: #fff; print-color-adjust: exact; -webkit-print-color-adjust: exact; }}
      .page {{ box-shadow: none; max-width: 100%; }}
      .lang-toggle, #inapp-banner {{ display: none !important; }}
      /* Slightly denser than on screen so the longer French text also fits on two A4 pages */
      body {{ line-height: 1.4; }}
      .left-col, .right-col {{ padding-bottom: 0; }}
      .exp-entry, .edu-entry, .cert-right-entry {{ margin-bottom: 10px; }}
      .rsection {{ margin-top: 14px; }}
      /* A sidebar list moves to the next page whole, with its heading (break-after: avoid below) */
      .contact-list, .lang-list, .skill-list {{ break-inside: avoid; page-break-inside: avoid; }}
      a, a:visited {{
        color: inherit !important;
        text-decoration: none !important;
        border-bottom: none !important;
        pointer-events: none;
      }}
      a::after {{ content: none !important; }}
      .exp-entry, .edu-entry, .cert-right-entry, .cert-sidebar,
      .rsection, .lsection {{
        break-inside: avoid;
        page-break-inside: avoid;
      }}
      .rsection, .lsection {{
        break-after: avoid;
        page-break-after: avoid;
      }}
    }}
  </style>
</head>
<body>
<div class="page">

  <!-- ═══════════════════════ HEADER ════════════════════════════ -->
  <header class="header">
    <div class="lang-toggle">
      <button id="pdf-btn" type="button" onclick="downloadPDF()">PDF</button>
      <button id="lang-btn" type="button" onclick="toggleLang()" lang="fr" aria-label="Version française">FR</button>
    </div>
    <div class="header-inner">
      <img class="header-photo" src="resources/photo.jpg" alt=""
           onerror="this.style.display='none';this.nextElementSibling.style.display='block';" />
      <div class="header-photo-placeholder" style="display:none;"></div>
      <div class="header-text">
        <h1>{data["name"]}</h1>
        <div class="header-rule"></div>
        <span class="subtitle">
          <span class="lang-en">{subtitle_en}</span>
          <span class="lang-fr">{subtitle_fr}</span>
        </span>
      </div>
    </div>
  </header>
  <div class="header-accent-strip"></div>

  <!-- ═══════════════════════ BODY ══════════════════════════════ -->
  <div class="body">

    <!-- ─────────────────── LEFT COLUMN ─────────────────────── -->
    <aside class="left-col">

      <!-- Profile -->
      <div class="lsection">
        {_section_title_left("Profile")}
        <div class="lsection-rule"></div>
      </div>
      <p class="profile-text">
        <span class="lang-en">{safe(left["profile"])}</span>
        <span class="lang-fr">{FR["profile"]}</span>
      </p>

      <!-- Contact -->
      <div class="lsection">
        {_section_title_left("Contact")}
        <div class="lsection-rule"></div>
      </div>
      <ul class="contact-list">
{contact_html}
      </ul>

      <!-- Languages -->
      <div class="lsection">
        {_section_title_left("Languages")}
        <div class="lsection-rule"></div>
      </div>
      <ul class="lang-list">
{lang_html}
      </ul>

      <!-- Certifications -->
      <div class="lsection">
        {_section_title_left("Certifications")}
        <div class="lsection-rule"></div>
      </div>
{cert_sidebar_html}

      <!-- Key Skills -->
      <div class="lsection">
        {_section_title_left("Key Skills")}
        <div class="lsection-rule"></div>
      </div>
      <ul class="skill-list">
{skills_html}
      </ul>

      <!-- Personal Traits -->
      <div class="lsection">
        {_section_title_left("Personal Traits")}
        <div class="lsection-rule"></div>
      </div>
      <ul class="skill-list">
{traits_html}
      </ul>

    </aside>

    <!-- ─────────────────── RIGHT COLUMN ────────────────────── -->
    <main class="right-col">

      <!-- Professional Experience -->
      <div class="rsection">
        <div class="rsection-head">
          <span class="rsection-bar"></span>
          <h2 class="rsection-title">
            {_bi("Professional Experience", FR["Professional Experience"])}
          </h2>
        </div>
        <div class="rsection-rule"></div>
      </div>

      {exp_html}

      <!-- Education -->
      <div class="rsection">
        <div class="rsection-head">
          <span class="rsection-bar"></span>
          <h2 class="rsection-title">
            {_bi("Education", FR["Education"])}
          </h2>
        </div>
        <div class="rsection-rule"></div>
      </div>

      {edu_html}

      <!-- Certifications -->
      <div class="rsection">
        <div class="rsection-head">
          <span class="rsection-bar"></span>
          <h2 class="rsection-title">Certifications</h2>
        </div>
        <div class="rsection-rule"></div>
      </div>

      {cert_right_html}

      <!-- Hobbies -->
      <div class="rsection">
        <div class="rsection-head">
          <span class="rsection-bar"></span>
          <h2 class="rsection-title">
            {_bi("Hobbies", FR["Hobbies"])}
          </h2>
        </div>
        <div class="rsection-rule"></div>
      </div>
      <p class="small-text" style="margin-top:6px;">
        <span class="lang-en">{hobbies_en}</span>
        <span class="lang-fr">{hobbies_fr}</span>
      </p>

      <!-- Other -->
      <div class="rsection">
        <div class="rsection-head">
          <span class="rsection-bar"></span>
          <h2 class="rsection-title">
            {_bi("Other", FR["Other"])}
          </h2>
        </div>
        <div class="rsection-rule"></div>
      </div>
      <p class="small-text" style="margin-top:6px;">
        <span class="lang-en">{other_en}</span>
        <span class="lang-fr">{other_fr}</span>
      </p>

    </main>
  </div><!-- .body -->

</div><!-- .page -->

  <div id="inapp-banner" role="status" style="display:none;position:fixed;bottom:0;left:0;right:0;background:#12343B;color:#fff;font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;font-size:9pt;padding:12px 16px;z-index:9999;align-items:center;justify-content:space-between;gap:12px;">
    <span>{_bi("To save as PDF, open this page in your browser from the app&#8217;s &#8943; menu, then tap PDF again.", FR["banner_fr"])}</span>
    <button type="button" onclick="document.getElementById('inapp-banner').style.display='none'" style="background:transparent;border:1px solid rgba(255,255,255,0.5);color:#fff;padding:4px 10px;border-radius:4px;cursor:pointer;font-family:inherit;font-size:9pt;white-space:nowrap;">{_bi("Got it", FR["banner_ok_fr"])}</button>
  </div>

<script>
  let currentLang = 'en';
  function downloadPDF() {{
    const ua = navigator.userAgent || '';
    const inApp = /FBAN|FBAV|Instagram|LinkedInApp|Twitter|Snapchat|Line\\/|MicroMessenger/.test(ua);
    if (inApp) {{
      const banner = document.getElementById('inapp-banner');
      banner.style.display = 'flex';
    }} else {{
      window.print();
    }}
  }}
  // The CSS shows the spans of the language named by <html lang>; the button offers the other one.
  function setLang(lang) {{
    currentLang = lang;
    document.documentElement.lang = lang;
    const btn = document.getElementById('lang-btn');
    btn.textContent = lang === 'en' ? 'FR' : 'EN';
    btn.lang = lang === 'en' ? 'fr' : 'en';
    btn.setAttribute('aria-label', lang === 'en' ? 'Version française' : 'English version');
  }}
  function toggleLang() {{
    setLang(currentLang === 'en' ? 'fr' : 'en');
    // Keep the language in the address so a copied link opens in it (?lang=fr)
    try {{
      const url = new URL(window.location.href);
      if (currentLang === 'fr') url.searchParams.set('lang', 'fr'); else url.searchParams.delete('lang');
      if (url.hash === '#fr') url.hash = '';
      history.replaceState(null, '', url);
    }} catch (e) {{ /* some file:// pages refuse replaceState: the switch still works */ }}
  }}
  if (new URLSearchParams(window.location.search).get('lang') === 'fr' || window.location.hash === '#fr') {{
    setLang('fr');
  }}
  // Saved PDFs are named after the document title: one name per language
  let titleBeforePrint = document.title;
  window.addEventListener('beforeprint', () => {{
    titleBeforePrint = document.title;
    document.title = '{print_name}_' + currentLang.toUpperCase();
  }});
  window.addEventListener('afterprint', () => {{ document.title = titleBeforePrint; }});
</script>
</body>

</html>""")

# ─── Entry point ─────────────────────────────────────────────────────────────

def regenerate(translate: bool = False, force: bool = False):
    try:
        if translate:
            from scripts.auto_translate import run as translate_run
            updates = translate_run(force=force)
            # Update the in-memory FR dict so render_html uses fresh translations
            FR["skills_fr"]    = updates["skills_fr"]
            FR["traits_fr"]    = updates["traits_fr"]
            FR["exp_items_fr"] = updates["exp_items_fr"]
        data = parse_tex(TEX_FILE)
        html = render_html(data)
        HTML_FILE.write_text(html, encoding="utf-8")
        print(f"[OK] {HTML_FILE.name} regenerated.")
    except Exception as e:
        print(f"[ERROR] {e}")
        import traceback; traceback.print_exc()

if __name__ == "__main__":
    if "--translate" in sys.argv or "--translate-force" in sys.argv:
        force = "--translate-force" in sys.argv
        regenerate(translate=True, force=force)
        sys.exit(0)

    if "--once" in sys.argv:
        regenerate(translate=True)
        sys.exit(0)

    try:
        from watchdog.observers import Observer
        from watchdog.events import FileSystemEventHandler
    except ImportError:
        print("watchdog not installed. Run:  pip install watchdog")
        sys.exit(1)

    class TexHandler(FileSystemEventHandler):
        def __init__(self):
            self._last = 0
        def on_modified(self, event):
            if Path(event.src_path).resolve() == TEX_FILE.resolve():
                now = time.time()
                if now - self._last > 1:   # debounce 1 s
                    self._last = now
                    regenerate(translate=True)

    print(f"Watching {TEX_FILE.name} — press Ctrl+C to stop.")
    regenerate(translate=True)   # run once on start

    observer = Observer()
    observer.schedule(TexHandler(), str(TEX_FILE.parent), recursive=False)
    observer.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()
