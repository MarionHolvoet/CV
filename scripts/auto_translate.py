"""
auto_translate.py — Google-Translate-powered automatic French translation for tex_watch.py

Keeps the French skills, traits and experience bullets in tex_watch.FR in step with the
English in the TeX. Each French entry is stored with the hash of the English it translates
(FR["fr_src"]); an entry is kept while that hash matches the current English, so hand-written
French survives a lost cache or a fresh clone. Only NEW or CHANGED English is translated
(the cache first, then Google Translate), and the results are written back into tex_watch.py.

Usage:
    python scripts/auto_translate.py            # translate new or changed entries
    python scripts/auto_translate.py --accept   # record the current French as translating the
                                                # current English (after a hand-written fix); offline
    python scripts/auto_translate.py --force    # retranslate everything (overwrites hand-written French)

Requires:
    pip install deep-translator
"""


import re
import sys
if hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
import json
import hashlib
from pathlib import Path

# ── Resolve paths ──────────────────────────────────────────────────────────────
SCRIPTS_DIR = Path(__file__).resolve().parent
REPO_DIR    = SCRIPTS_DIR.parent
sys.path.insert(0, str(REPO_DIR))

TEX_FILE        = REPO_DIR / "CV_Marion_Holvoet.tex"
TEX_WATCH_FILE  = REPO_DIR / "tex_watch.py"
CACHE_FILE      = REPO_DIR / ".translation_cache.json"   # hash → FR text


# ── Cache helpers ──────────────────────────────────────────────────────────────
def load_cache() -> dict:
    if CACHE_FILE.exists():
        return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    return {}

def save_cache(cache: dict):
    CACHE_FILE.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")

def cache_key(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


# ── Translation ────────────────────────────────────────────────────────────────
# Terms that must NOT be translated (passed through DeepL as non-translatable)
GLOSSARY_TERMS = [
    "C++", "Go", "Python", "JavaScript", "CMake", "Git", "GitLab", "Docker",
    "Yocto", "Mender", "Perforce", "REST API", "HTTPS", "HDF5",
    "GoogleTest", "Pytest", "CI/CD", "Qt", "Svelte", "GitHub Copilot",
    "Boost", "Embedded Linux", "ARM", "x86", "Linux", "MacOS", "Windows", "OTA",
    "Tizen", "Node.js", "Modbus", "STM32", "SDK", "I2C", "OOP", "UML", "arc42",
]

# Masculine → feminine corrections for strings that describe Marion (personal traits only):
# Google Translate produces masculine agreements. Not applied to skills or bullets, where
# "clair", "professionnel" or "indépendant" usually agree with a masculine noun.
FEMININE_CORRECTIONS = [
    # adjectives / participles
    (r"\baxé\b",           "axée"),
    (r"\bspécialisé\b",    "spécialisée"),
    (r"\bcertifié\b",      "certifiée"),
    (r"\bprofessionnel\b", "professionnelle"),
    (r"\bindépendant\b",   "indépendante"),
    (r"\btravailleur\b",   "travailleuse"),
    (r"\bpenseur\b",       "penseuse"),
    (r"\bpositif\b",       "positive"),
    (r"\bclair\b",         "claire"),
    (r"\bcommunicateur\b", "communicatrice"),
    (r"\bcollaboratif\b",  "collaborative"),
    (r"\borienté\b",       "orientée"),
    # nouns
    (r"\bstagiaire chercheur\b", "stagiaire chercheuse"),
    (r"\badministrateur\b",      "administratrice"),
    (r"\bDéfenseur\b",           "Défenseure"),
    # word-order fixes (must come after gender corrections above)
    (r"GitLab\s+administratrice\b", "Administratrice GitLab"),
]

def _apply_feminine(text: str) -> str:
    """Apply feminine grammar corrections to a translated French string."""
    import re as _re
    for pattern, replacement in FEMININE_CORRECTIONS:
        def _make_repl(repl):
            def _repl(m):
                # Preserve leading capitalisation of the matched token
                return repl[0].upper() + repl[1:] if m.group(0)[0].isupper() else repl
            return _repl
        text = _re.sub(pattern, _make_repl(replacement), text, flags=_re.IGNORECASE)
    return text

def _fix_capitalization(text: str) -> str:
    """Capitalize first letter after bold closing tags and sentence boundaries."""
    import re as _re
    # After </b> + whitespace (incl. \xa0 inserted by Google for French punctuation)
    text = _re.sub(
        r'(</b>[\xa0\s]+)([a-z\u00e0-\u00ff])',
        lambda m: m.group(1) + m.group(2).upper(),
        text,
    )
    # After ". ": capitalize first letter of next sentence
    text = _re.sub(
        r'(\.\s+)([a-z\u00e0-\u00ff])',
        lambda m: m.group(1) + m.group(2).upper(),
        text,
    )
    return text

def translate_text(text: str, cache: dict, force: bool = False, feminine: bool = False) -> str:
    """Translate a single string EN→FR, using cache to avoid redundant API calls.
    feminine=True applies FEMININE_CORRECTIONS (strings that describe Marion)."""
    try:
        from deep_translator import GoogleTranslator
    except ImportError:
        print("[translate] ERROR: deep-translator not installed. Run: pip install deep-translator")
        sys.exit(1)

    key = cache_key(text)
    if not force and key in cache:
        return cache[key]

    # Protect HTML entities (e.g. &amp;) so the translator cannot mangle them
    entity_map = {}
    protected = text
    for m in re.finditer(r'&[a-z]+;', text):
        entity = m.group(0)
        if entity not in entity_map.values():
            ph = f"ENT{len(entity_map):02d}"
            entity_map[ph] = entity
    for ph, entity in entity_map.items():
        protected = protected.replace(entity, ph)

    # Protect known tech terms with placeholders so Google Translate leaves them alone
    placeholders = {}
    for term in sorted(GLOSSARY_TERMS, key=len, reverse=True):
        if term in protected:
            ph = f"TECH{len(placeholders):03d}"
            placeholders[ph] = term
            protected = protected.replace(term, ph)

    translated = GoogleTranslator(source="en", target="fr").translate(protected)

    # Restore tech-term placeholders
    for ph, term in placeholders.items():
        translated = translated.replace(ph, term)

    # Restore HTML entities
    for ph, entity in entity_map.items():
        translated = translated.replace(ph, entity)

    # Fix "et amp;" mangling introduced by some translator versions
    import re as _re2
    translated = _re2.sub(r'\bet amp;(\s)', r'&amp;\1', translated)

    # Apply feminine grammar corrections
    if feminine:
        translated = _apply_feminine(translated)

    # Fix sentence-start capitalisation lost during translation
    translated = _fix_capitalization(translated)

    cache[key] = translated
    return translated


def translate_list(items: list, cache: dict, force: bool) -> list:
    return [translate_text(item, cache, force) for item in items]


# ── Parse current EN content from tex_watch ───────────────────────────────────
def get_current_en_content() -> dict:
    """Import tex_watch and parse the TeX to get current English content."""
    import tex_watch
    data = tex_watch.parse_tex(TEX_FILE)
    left  = data["left"]
    right = data["right"]

    # "key" is the entry's key in FR["exp_items_fr"], as render_html pairs them
    companies = [
        {"key": key, "items": exp["items"]}
        for key, exp in zip(tex_watch.exp_fr_keys(right["experience"]), right["experience"])
    ]

    return {
        "profile":   left.get("profile_raw", ""),
        "skills":    left["skills"],
        "traits":    left["traits"],
        "companies": companies,
        "edu":       right["education"],
    }


# ── Write back to tex_watch.py ─────────────────────────────────────────────────
def _replace_list_in_source(source: str, section_key: str, new_items: list) -> str:
    """
    Replace the list values for a given key inside the FR dict in tex_watch.py source.
    Handles both "skills_fr" / "traits_fr" style and nested "exp_items_fr" sub-keys.
    """
    # Build the replacement list literal
    items_str = ",\n        ".join(f'"{item}"' for item in new_items)
    replacement = f'[\n        {items_str},\n    ]'

    pattern = rf'("{re.escape(section_key)}"\s*:\s*)\[.*?\]'
    new_source = re.sub(pattern, lambda m: m.group(1) + replacement, source, flags=re.DOTALL)
    return new_source


def _replace_nested_list_in_source(source: str, outer_key: str, inner_key: str, new_items: list) -> str:
    """Replace a list inside a nested dict (e.g. exp_items_fr → "Metrolab Technology SA")."""
    items_str = ",\n            ".join(f'"{item}"' for item in new_items)
    replacement_list = f'[\n            {items_str},\n        ]'

    # Find the outer dict block
    outer_pattern = rf'("{re.escape(outer_key)}"\s*:\s*\{{)(.*?)(\}})'
    outer_match = re.search(outer_pattern, source, re.DOTALL)
    if not outer_match:
        print(f"[translate] WARNING: {outer_key!r} not found in tex_watch.py: not saved")
        return source

    inner_block = outer_match.group(2)
    inner_pattern = rf'("{re.escape(inner_key)}"\s*:\s*)\[.*?\]'
    if re.search(inner_pattern, inner_block, re.DOTALL):
        new_inner = re.sub(inner_pattern, lambda m: m.group(1) + replacement_list, inner_block, flags=re.DOTALL)
    else:   # new entry: append it to the dict
        new_inner = inner_block.rstrip() + f'\n        "{inner_key}": {replacement_list},\n    '

    return source[:outer_match.start(2)] + new_inner + source[outer_match.end(2):]


# ── Main ───────────────────────────────────────────────────────────────────────
def sync_list(label: str, items_en: list, fr_items: list, fr_src: list, cache: dict,
              force: bool = False, accept: bool = False, feminine: bool = False) -> tuple[list, list]:
    """French list for items_en, index-matched, and the source hash of each entry.

    An existing French entry is kept while fr_src records the hash of the current English
    (the cache is then updated with it); otherwise the English is translated: from the cache
    when it was translated before, else by Google Translate. accept=True keeps every existing
    entry and records the current English as its source, without translating anything."""
    new_fr, new_src = [], []
    for i, en in enumerate(items_en):
        h = cache_key(en)
        existing = fr_items[i] if i < len(fr_items) else ""
        recorded = fr_src[i] if i < len(fr_src) else None
        if existing and not force and (accept or recorded == h):
            fr = existing
            cache[h] = fr
        else:
            fr = translate_text(en, cache, force, feminine=feminine)
            print(f"  {label} {i}: {en!r} -> {fr!r}")
        new_fr.append(fr)
        new_src.append(h)
    return new_fr, new_src


def run(force: bool = False, accept: bool = False) -> dict:
    """Translate new/changed EN strings and write them back to tex_watch.py.
    Returns the updated FR lists so callers can update their in-memory FR directly."""
    import tex_watch

    print("[translate] Loading cache...")
    cache = load_cache()
    cache_before = dict(cache)

    print("[translate] Parsing TeX for current EN content...")
    en = get_current_en_content()

    FR = tex_watch.FR
    src = FR.get("fr_src", {})
    source = TEX_WATCH_FILE.read_text(encoding="utf-8")
    original_source = source
    new_src = {}

    print("[translate] Checking skills...")
    new_skills, new_src["skills_fr"] = sync_list(
        "skill", en["skills"], FR["skills_fr"], src.get("skills_fr", []), cache, force, accept)
    if new_skills != FR["skills_fr"]:
        source = _replace_list_in_source(source, "skills_fr", new_skills)

    print("[translate] Checking traits...")
    new_traits, new_src["traits_fr"] = sync_list(
        "trait", en["traits"], FR["traits_fr"], src.get("traits_fr", []), cache, force, accept,
        feminine=True)
    if new_traits != FR["traits_fr"]:
        source = _replace_list_in_source(source, "traits_fr", new_traits)

    print("[translate] Checking experience bullets...")
    exp_fr = dict(FR["exp_items_fr"])
    for company in en["companies"]:
        key = company["key"]
        existing = FR["exp_items_fr"].get(key, [])
        exp_fr[key], new_src[key] = sync_list(
            key, company["items"], existing, src.get(key, []), cache, force, accept)
        if exp_fr[key] != existing:
            source = _replace_nested_list_in_source(source, "exp_items_fr", key, exp_fr[key])

    for key, hashes in new_src.items():
        if hashes != src.get(key):
            source = _replace_nested_list_in_source(source, "fr_src", key, hashes)

    # ── Write back ──
    if source != original_source:
        print("[translate] Writing updated translations to tex_watch.py...")
        TEX_WATCH_FILE.write_text(source, encoding="utf-8")
    if cache != cache_before:
        save_cache(cache)
    if source == original_source and cache == cache_before:
        print("[translate] All translations up to date — nothing to do.")
    else:
        print("[translate] Done.")

    return {
        "skills_fr":    new_skills,
        "traits_fr":    new_traits,
        "exp_items_fr": exp_fr,
    }


if __name__ == "__main__":
    run(force="--force" in sys.argv, accept="--accept" in sys.argv)
