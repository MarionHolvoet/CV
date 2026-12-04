# Marion Holvoet — CV

Live at **[marionholvoet.github.io/CV](https://marionholvoet.github.io/CV/)**

---

## Overview

Single-file bilingual CV (English / French) generated from a LaTeX source.

**Architecture:**

![Architecture diagram](./resources/Live-CV-Arch.jpg)

| File | Role |
|---|---|
| `CV_Marion_Holvoet.tex` | **Source of truth** — edit this to update the CV |
| `tex_watch.py` | Converts the TeX source to `index.html` automatically on save |
| `index.html` | Generated HTML — do not edit by hand |
| `main.go` | Minimal Go web server for self-hosted deployment |
| `scripts/pre-commit` | Optional Git pre-commit hook — auto-translates missing FR entries and regenerates `index.html` before each commit |
| `scripts/auto_translate.py` | Google Translate integration — syncs FR translations into `tex_watch.py` |
| `scripts/run_server.sh` | Restart loop for self-hosted deployment (pull → build → run) |
| `go.mod` | Go module file — required for `go build` |
| `resources/photo.jpg` | Profile photo |

---

## Editing the CV

Only edit `CV_Marion_Holvoet.tex`. Run the watcher to auto-regenerate `index.html`:

```bash
# One-time regeneration
python tex_watch.py --once

# Watch mode — regenerates index.html every time the .tex file is saved
python tex_watch.py
```

Requires Python 3.9+ and `watchdog`:

```bash
pip install watchdog
```

---

## Git hooks

An optional `pre-commit` hook is provided in `scripts/`. Before each commit it:
1. Runs `tex_watch.py --translate`, which sends new or changed English strings to Google Translate and writes the French into `tex_watch.py`
2. Regenerates `index.html` from the TeX source
3. Stages the updated files into the same commit

Machine translation is a first draft: review the French it writes before pushing. Without the hook, run `python tex_watch.py --once` yourself before committing.

**Install (Linux / macOS / Git Bash on Windows):**
```bash
cp scripts/pre-commit .git/hooks/pre-commit
chmod +x .git/hooks/pre-commit
```

**Install (PowerShell on Windows):**
```powershell
Copy-Item scripts/pre-commit .git/hooks/pre-commit
```

---

## Auto-translation (Google Translate)

French translations are stored directly in `tex_watch.py` and kept in sync automatically. Every time you save the TeX file (watch mode), run `--once`, or commit with the pre-commit hook installed, the translator checks each English skill, trait and experience bullet and retranslates only those that are new or changed.

Each French entry is stored with a hash of the English it translates (`FR["fr_src"]` in `tex_watch.py`, committed). An entry is kept as long as that hash matches the English in the TeX, so hand-written French survives a lost cache, a fresh clone or a CI run; it is replaced by a machine translation only when its English changes. After you change an English string **and** write its French by hand, record the pair without calling Google Translate:

```bash
python scripts/auto_translate.py --accept
```

`tests/test_fr_alignment.py` fails when an English string changed without its French.

Translation is powered by **Google Translate** via the `deep-translator` Python library — free, no account or API key required:

```bash
pip install deep-translator
```

You can also trigger it manually:

```bash
# Translate missing/changed entries only
python tex_watch.py --translate

# Retranslate everything from scratch (overwrites hand-written French)
python tex_watch.py --translate-force
```

A local cache (`.translation_cache.json`, gitignored) avoids translating the same English twice; it is not needed to keep existing French.

**Protected terms** — `GLOSSARY_TERMS` in `scripts/auto_translate.py` lists tokens (e.g. `GitLab`, `CI/CD`, `C++`) that are substituted out before translation and restored afterwards, preventing mistranslation of proper nouns and acronyms.

**Feminine grammar** — `FEMININE_CORRECTIONS` in `scripts/auto_translate.py` is a list of regex replacements that correct masculine-defaulting adjectives and nouns (e.g. `travailleur → travailleuse`). They are applied to personal traits only, which describe Marion; in skills and bullets the same words usually agree with a masculine noun.

**French typography** — `render_html` adds a no-break space before `:` and a narrow no-break space before `;`, `!` and `?` in every French span, so the French strings can be typed with ordinary spaces.

---

## GitHub Pages deployment

GitHub Pages is configured to serve from the **`main` branch, root (`/`)**.

To publish an update:

```bash
python tex_watch.py --once   # regenerate index.html from the .tex (translates changed English)
git add CV_Marion_Holvoet.tex tex_watch.py index.html
git commit -m "your message"
git push
```

GitHub Pages will automatically redeploy at `https://marionholvoet.github.io/CV/`.

> **Note:** `index.html` references `resources/photo.jpg` for the profile photo.
> Make sure that file is committed and present in the repo.

---

## PDF download / LinkedIn in-app browser

The **PDF** button calls `window.print()` to trigger the browser's save-to-PDF dialog. The page prints on A4, and the suggested file name is `Marion_Holvoet_CV_EN` or `Marion_Holvoet_CV_FR` depending on the language shown.

LinkedIn (and some other apps) open links in a built-in WebView that blocks `window.print()`. In that case a banner in the current language appears at the bottom of the page instead:

> *"To save as PDF, open this page in your browser from the app's ⋯ menu, then tap PDF again."*

The banner has no link (the app decides how pages open); it is dismissed with the "Got it" button.

## Language links

The page opens in English. `https://marionholvoet.github.io/CV/?lang=fr` (or `#fr`) opens it in French, and the FR/EN button updates the address, so a copied link keeps the language.

---

## Self-hosted deployment (Go server)

The Go server exposes the CV at `/marion` and handles a GitHub webhook at `/exit`
for graceful remote restarts. When the webhook fires, the server exits; `run_server.sh`
then pulls the latest code, rebuilds, and restarts automatically.

**First-time setup on the server:**
```bash
cd src/resources
export GITHUB_WEBHOOK_SECRET=your_secret
nohup bash scripts/run_server.sh > server.log 2>&1 &
```

**Manual one-shot build (no auto-restart):**
```bash
go build -buildvcs=false -o main main.go
./main   # starts on :12345
```

Set the `GITHUB_WEBHOOK_SECRET` environment variable to validate webhook calls.

---

## Automated Tests

The `tests/` directory contains Python and Go tests covering:
- **Core logic:** TeX parsing, HTML rendering, translation cache, and CLI entry points
- **Edge cases:** Invalid/malformed TeX, empty sections, error handling
- **Static file serving:** Ensures the Go server serves files (e.g. profile photo)
- **Go server:** HTTP handler, signature validation, and webhook logic

Tests run automatically in CI (see `.github/workflows/ci.yml`); a failing test stops the deployment.
`tests/test_tex_watch_cli.py` runs the real CLI, which calls Google Translate and rewrites the French strings in `tex_watch.py`, so CI skips it.

**Run the Python tests locally:**
```bash
pip install pytest requests coverage
coverage run -m pytest tests --ignore=tests/test_tex_watch_cli.py
coverage report
```

**Run Go tests locally:**
```bash
go test ./...
```


