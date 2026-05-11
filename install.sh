#!/usr/bin/env bash
# Personalized Podcast Stack — one-shot installer for macOS
# Usage:  ./install.sh    (run from inside the cloned repo)

set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="${HOME}/.claude/skills/personalized-podcast"
DATA_DIR="${HOME}/.personalized-podcast"

bold() { printf "\033[1m%s\033[0m\n" "$*"; }
ok() { printf "  \033[32m✓\033[0m %s\n" "$*"; }

bold "==> Personalized Podcast Stack installer"
echo

# 1. macOS prerequisites
if ! command -v brew >/dev/null; then
  echo "❌ Homebrew not found. Install it first: https://brew.sh"
  exit 1
fi
bold "[1/7] System dependencies"
brew install -q ffmpeg gh pipx python@3.12 2>&1 | grep -v "already installed" || true
pipx ensurepath --quiet || true
ok "ffmpeg gh pipx python@3.12 ready"

# 2. Clone upstream skill
bold "[2/7] Upstream personalized-podcast skill"
if [ ! -d "$SKILL_DIR" ]; then
  mkdir -p "$(dirname "$SKILL_DIR")"
  gh repo clone zarazhangrui/personalized-podcast "$SKILL_DIR" -- --quiet
  ok "cloned to $SKILL_DIR"
else
  ok "already at $SKILL_DIR"
fi

# 3. Data dir + Python venv + skill deps
bold "[3/7] Data dir + Python venv"
mkdir -p "$DATA_DIR"/{scripts_output,episodes,logs,workflow}
if [ ! -d "$DATA_DIR/venv" ]; then
  python3 -m venv "$DATA_DIR/venv"
  "$DATA_DIR/venv/bin/pip" install --quiet --upgrade pip
  "$DATA_DIR/venv/bin/pip" install --quiet httpx pydub pyyaml python-dotenv jinja2 audioop-lts
  ok "venv created with deps"
else
  ok "venv exists"
fi

# 4. Config + .env scaffolding (don't overwrite if user already customized)
bold "[4/7] Config files"
for f in config.zh.yaml config.en.yaml; do
  if [ ! -f "$DATA_DIR/$f" ]; then
    cp "$REPO_DIR/config/$f" "$DATA_DIR/$f"
    ok "installed $DATA_DIR/$f"
  else
    ok "$f already exists (leaving alone)"
  fi
done
if [ ! -L "$DATA_DIR/config.yaml" ] && [ ! -f "$DATA_DIR/config.yaml" ]; then
  ln -sf "$DATA_DIR/config.zh.yaml" "$DATA_DIR/config.yaml"
  ok "config.yaml → config.zh.yaml (default to zh; flip with podcast-zh / podcast-en aliases)"
fi
if [ ! -f "$DATA_DIR/.env" ]; then
  cp "$REPO_DIR/config/.env.example" "$DATA_DIR/.env"
  echo "  ⚠️  $DATA_DIR/.env created from template — open it and add your FISH_API_KEY"
fi

# 5. Apply skill overrides (patched speak.py + PROMPT)
bold "[5/7] Skill overrides"
cp "$REPO_DIR/skill_overrides/speak.py" "$SKILL_DIR/scripts/speak.py"
ok "applied patched speak.py (timeline.json output)"
if [ -f "$REPO_DIR/skill_overrides/PROMPT.zh.md" ]; then
  cp "$REPO_DIR/skill_overrides/PROMPT.zh.md" "$SKILL_DIR/PROMPT.zh.md"
  ln -sf "$SKILL_DIR/PROMPT.zh.md" "$SKILL_DIR/PROMPT.md"
  ok "installed PROMPT.zh.md (K叔 / S姐) and pointed PROMPT.md → zh"
fi

# 6. Workflow scripts
bold "[6/7] Workflow scripts"
cp "$REPO_DIR/workflow/"*.py "$DATA_DIR/workflow/"
ok "installed md_to_script.py / script_to_md.py / estimate_timeline.py"

# 7. NotebookLM CLI (optional but used by 「说不清的事」workflow)
bold "[7/7] NotebookLM CLI"
if ! command -v notebooklm >/dev/null; then
  PY312="$(brew --prefix)/bin/python3.12"
  pipx install --quiet --python "$PY312" \
    "notebooklm-py[browser,cookies] @ git+https://github.com/win4r/notebooklm-py@v0.3.4-hermes.4"
  ~/.local/pipx/venvs/notebooklm-py/bin/playwright install --quiet chromium
  notebooklm skill install --target all >/dev/null
  ok "notebooklm installed (Python 3.12 required for rookiepy)"
else
  ok "notebooklm already installed"
fi

echo
bold "✅ Install complete."
echo
cat <<EOF
Next steps:
  1) Open $DATA_DIR/.env and paste your Fish Audio API key
       (get one at https://fish.audio/app/api-keys/)

  2) Log into Google in Chrome, then run:
       notebooklm login --browser-cookies chrome

  3) Optional — auto-refresh cookie. Add to ~/.zshrc:
       export NOTEBOOKLM_REFRESH_CMD="notebooklm login --browser-cookies chrome"

  4) Read docs/WORKFLOW.md for the production pipeline.

Smoke test:
  $DATA_DIR/venv/bin/python -c "import speak" 2>/dev/null || true
  echo "Try: speak.py --help"
EOF
