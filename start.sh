#!/usr/bin/env bash
set -euo pipefail

# -----------------------------
# Defaults (override via flags)
# -----------------------------
BACKEND=""                       # ollama | gpt4all | llamacpp (empty = interactive selection)
MODEL=""                         # Will be set based on backend if not provided (empty = interactive selection)
MODE="chat"                      # chat | ask
PROMPT=""                        # used when MODE=ask
CTX="4096"                       # context for llamacpp and (pass-through) ollama
VENV_DIR=".venv"
HISTORY_FILE=".chat_history.json"
INTERACTIVE="true"               # true | false (enable interactive menus when backend/model not specified)

# URLs to download .gguf (required for gpt4all/llamacpp if MODEL path not present)
GPT4ALL_URL=""                   # e.g., https://gpt4all.io/models/gguf/YourModel.gguf
LLAMACPP_URL=""                  # e.g., https://huggingface.co/.../YourModel.gguf

# Default models and URLs for each backend
DEFAULT_OLLAMA_MODEL="llama3.1"
DEFAULT_GPT4ALL_MODEL="orca-mini-3b-gguf2-q4_0.gguf"
DEFAULT_GPT4ALL_URL=""  # GPT4All will auto-download from their registry
DEFAULT_LLAMACPP_MODEL="models/llama-2-7b-chat.Q4_K_M.gguf"
DEFAULT_LLAMACPP_URL="https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf"

# -----------------------------
# Helpers
# -----------------------------
log() { printf "\033[1;36m[setup]\033[0m %s\n" "$*"; }
err() { printf "\033[1;31m[error]\033[0m %s\n" "$*" >&2; exit 1; }

usage() {
  cat <<'EOF'
Usage:
  ./start.sh [--backend ollama|gpt4all|llamacpp]
             [--model <name-or-path>]
             [--mode chat|ask] [--prompt "question if ask mode"]
             [--ctx 4096] [--venv .venv]
             [--gpt4all-url <url>] [--llamacpp-url <url>]
             [--history .chat_history.json]
             [--interactive|--no-interactive]

Examples:
  # Interactive mode (default) - shows model selection and generation menus
  ./start.sh

  # Interactive mode with specific backend
  ./start.sh --backend llamacpp

  # Traditional mode - specify everything explicitly
  ./start.sh --backend ollama --model llama3.1 --mode chat

  # Ask one-shot with Ollama
  ./start.sh --backend ollama --model llama3.1 --mode ask --prompt "Explain CAP theorem"

  # GPT4All: download a .gguf (first run) then chat
  ./start.sh --backend gpt4all --model models/Mistral-7B-Instruct.Q4_K_M.gguf \
             --gpt4all-url https://example.com/Mistral-7B-Instruct.Q4_K_M.gguf

  # llama.cpp: download a .gguf (first run) then chat
  ./start.sh --backend llamacpp --model models/Llama-3.1-8B-Instruct.Q4_K_M.gguf \
             --llamacpp-url https://example.com/Llama-3.1-8B-Instruct.Q4_K_M.gguf

  # Disable interactive menus
  ./start.sh --no-interactive --backend ollama --model llama3.1
EOF
  exit 0
}

# -----------------------------
# Parse flags
# -----------------------------
while [[ $# -gt 0 ]]; do
  case "$1" in
    --backend) BACKEND="${2:-}"; shift 2 ;;
    --model|-m) MODEL="${2:-}"; shift 2 ;;
    --mode) MODE="${2:-}"; shift 2 ;;
    --prompt) PROMPT="${2:-}"; shift 2 ;;
    --ctx) CTX="${2:-}"; shift 2 ;;
    --venv) VENV_DIR="${2:-}"; shift 2 ;;
    --gpt4all-url) GPT4ALL_URL="${2:-}"; shift 2 ;;
    --llamacpp-url) LLAMACPP_URL="${2:-}"; shift 2 ;;
    --history) HISTORY_FILE="${2:-}"; shift 2 ;;
    --interactive) INTERACTIVE="true"; shift ;;
    --no-interactive) INTERACTIVE="false"; shift ;;
    -h|--help) usage ;;
    *) err "Unknown arg: $1 (use --help)" ;;
  esac
done

# -----------------------------
# Set default models based on backend
# -----------------------------
if [[ -z "${MODEL}" ]]; then
  case "${BACKEND}" in
    ollama)
      MODEL="${DEFAULT_OLLAMA_MODEL}"
      ;;
    gpt4all)
      MODEL="${DEFAULT_GPT4ALL_MODEL}"
      if [[ -z "${GPT4ALL_URL}" ]]; then
        GPT4ALL_URL="${DEFAULT_GPT4ALL_URL}"
      fi
      ;;
    llamacpp|llama.cpp)
      MODEL="${DEFAULT_LLAMACPP_MODEL}"
      if [[ -z "${LLAMACPP_URL}" ]]; then
        LLAMACPP_URL="${DEFAULT_LLAMACPP_URL}"
      fi
      BACKEND="llamacpp"
      ;;
  esac
fi

# -----------------------------
# Pre-flight checks
# -----------------------------
[[ -f "local_llm_cli.py" ]] || err "local_llm_cli.py not found in current directory."

command -v python3 >/dev/null 2>&1 || err "python3 not found. Install Python 3.10+."
command -v curl >/dev/null 2>&1 || err "curl is required."

# -----------------------------
# Python venv & deps
# -----------------------------
log "Creating venv at ${VENV_DIR} (if missing)…"
python3 -m venv "${VENV_DIR}"
# shellcheck disable=SC1090
source "${VENV_DIR}/bin/activate"

VENV_PY="$(python -c 'import sys; print(sys.executable)')"

log "Upgrading pip/setuptools/wheel…"
"$VENV_PY" -m pip install --upgrade pip setuptools wheel

log "Installing packages from requirements.txt…"
if [[ -f "requirements.txt" ]]; then
  "$VENV_PY" -m pip install -r requirements.txt
else
  log "No requirements.txt found, installing core packages…"
  "$VENV_PY" -m pip install 'typer[all]' rich requests
  
  # In interactive mode, install all backend packages to support any selection
  if [[ "${INTERACTIVE}" == "true" && -z "${BACKEND}" ]]; then
    log "Interactive mode: installing all backend packages…"
    "$VENV_PY" -m pip install gpt4all llama-cpp-python
  else
    case "${BACKEND}" in
      ollama)
        log "Backend: ollama → no extra Python deps needed."
        ;;
      gpt4all)
        log "Backend: gpt4all → installing package…"
        "$VENV_PY" -m pip install gpt4all
        ;;
      llamacpp|llama.cpp)
        log "Backend: llama.cpp → installing package…"
        "$VENV_PY" -m pip install llama-cpp-python
        BACKEND="llamacpp"
        ;;
      *)
        if [[ -n "${BACKEND}" ]]; then
          err "Unsupported backend: ${BACKEND}"
        fi
        ;;
    esac
  fi
fi

# -----------------------------
# Backend-specific setup
# -----------------------------
install_ollama() {
  log "Installing Ollama..."
  if [[ "$OSTYPE" == "darwin"* ]]; then
    # macOS - check if Homebrew is available
    if command -v brew >/dev/null 2>&1; then
      log "Installing Ollama via Homebrew..."
      brew install ollama
    else
      log "Homebrew not found. Installing Ollama via curl..."
      curl -fsSL https://ollama.com/install.sh | sh
    fi
  elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    log "Installing Ollama via curl..."
    curl -fsSL https://ollama.com/install.sh | sh
  else
    err "Unsupported OS: $OSTYPE. Please install Ollama manually from https://ollama.com/download"
  fi
}

ensure_ollama() {
  if ! command -v ollama >/dev/null 2>&1; then
    log "Ollama CLI not found. Installing automatically..."
    install_ollama
    
    # Verify installation
    if ! command -v ollama >/dev/null 2>&1; then
      err "Ollama installation failed. Please install manually from https://ollama.com/download"
    fi
    log "Ollama installed successfully!"
  fi
  
  # Start server if not up
  local check_url="http://localhost:11434/api/tags"
  if ! curl -fsS "$check_url" >/dev/null 2>&1; then
    log "Starting 'ollama serve' in background…"
    nohup ollama serve >/dev/null 2>&1 &
    # wait for it
    for i in {1..30}; do
      if curl -fsS "$check_url" >/dev/null 2>&1; then
        break
      fi
      sleep 1
    done
    curl -fsS "$check_url" >/dev/null 2>&1 || err "Ollama server did not become ready on :11434."
  fi
}

download_if_missing() {
  local dest="$1"; shift
  local url="$1"; shift
  if [[ -f "$dest" ]]; then
    log "Model already exists: $dest"
  else
    mkdir -p "$(dirname "$dest")"
    log "Downloading model → $dest"
    curl -fL --progress-bar "$url" -o "$dest" || err "Download failed: $url"
  fi
}

# Skip backend-specific setup in interactive mode when backend is not specified
if [[ "${INTERACTIVE}" == "true" && -z "${BACKEND}" ]]; then
  log "Interactive mode: skipping backend-specific setup (will be handled by CLI)…"
else
  case "${BACKEND}" in
    ollama)
      ensure_ollama
      log "Pulling Ollama model: ${MODEL}"
      ollama pull "${MODEL}"
      ;;
    gpt4all)
      # GPT4All handles model downloading automatically from their registry
      log "GPT4All will auto-download model: ${MODEL}"
      ;;
    llamacpp)
      if [[ ! -f "${MODEL}" ]]; then
        [[ -n "${LLAMACPP_URL}" ]] || err "MODEL '${MODEL}' not found. Provide --llamacpp-url to download."
        download_if_missing "${MODEL}" "${LLAMACPP_URL}"
      fi
      ;;
    *)
      if [[ -n "${BACKEND}" ]]; then
        err "Unsupported backend: ${BACKEND}"
      fi
      ;;
  esac
fi

# -----------------------------
# Run the app
# -----------------------------
if [[ "${INTERACTIVE}" == "true" && -z "${BACKEND}" ]]; then
  log "Launching local_llm_cli.py in interactive mode…"
else
  log "Launching local_llm_cli.py (${BACKEND})…"
fi

# Build command arguments based on interactive mode and specified parameters
CLI_ARGS=()
CLI_ARGS+=("--ctx" "$CTX")
CLI_ARGS+=("--history" "$HISTORY_FILE")

# Add interactive flag
if [[ "${INTERACTIVE}" == "true" ]]; then
  CLI_ARGS+=("--interactive")
else
  CLI_ARGS+=("--no-interactive")
fi

# Add backend and model if specified (for non-interactive or partial interactive mode)
if [[ -n "${BACKEND}" ]]; then
  CLI_ARGS+=("--backend" "$BACKEND")
fi
if [[ -n "${MODEL}" ]]; then
  CLI_ARGS+=("--model" "$MODEL")
fi

if [[ "${MODE}" == "ask" ]]; then
  [[ -n "${PROMPT}" ]] || err "--mode ask requires --prompt"
  exec "$VENV_PY" local_llm_cli.py ask "${PROMPT}" "${CLI_ARGS[@]}"
else
  exec "$VENV_PY" local_llm_cli.py chat "${CLI_ARGS[@]}"
fi
