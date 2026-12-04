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

French translations are stored directly in `tex_watch.py` and kept in sync automatically. Every time you save the TeX file (watch mode), run `--once`, or commit with the pre-commit hook installed, the translator checks each English bullet against the current FR strings in `tex_watch.py` and retranslates any that are new or changed.

Translation is powered by **Google Translate** via the `deep-translator` Python library — free, no account or API key required:

```bash
pip install deep-translator
```

You can also trigger it manually:

```bash
# Translate missing/changed entries only
python tex_watch.py --translate

# Retranslate everything from scratch
python tex_watch.py --translate-force
```

A local cache (`.translation_cache.json`, gitignored) speeds up repeated runs by skipping strings that haven't changed.

**Protected terms** — `GLOSSARY_TERMS` in `scripts/auto_translate.py` lists tokens (e.g. `GitLab`, `CI/CD`, `C++`) that are substituted out before translation and restored afterwards, preventing mistranslation of proper nouns and acronyms.

**Feminine grammar** — `FEMININE_CORRECTIONS` in `scripts/auto_translate.py` is a list of regex replacements applied after every translation to correct masculine-defaulting adjectives and nouns (e.g. `administrateur → administratrice`).

---

## GitHub Pages deployment

GitHub Pages is configured to serve from the **`main` branch, root (`/`)**.

To publish an update:

```bash
python tex_watch.py --once   # regenerate index.html from the .tex
git add CV_Marion_Holvoet.tex index.html
git commit -m "your message"
git push
```

GitHub Pages will automatically redeploy at `https://marionholvoet.github.io/CV/`.

> **Note:** `index.html` references `resources/photo.jpg` for the profile photo.
> Make sure that file is committed and present in the repo.

---

## PDF download / LinkedIn in-app browser

The **PDF** button calls `window.print()` to trigger the browser's save-to-PDF dialog.

LinkedIn (and some other apps) open links in a built-in WebView that blocks `window.print()`. In that case a banner appears at the bottom of the page:

> *"To save as PDF, **open in browser ↗**"*

Tapping the link opens the page URL in the system browser (Safari / Chrome), from where the user can print/save normally. The banner is dismissed with the "Got it" button.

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


