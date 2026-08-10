#!/bin/bash
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
OLLAMA_BIN="$SCRIPT_DIR/bin/bin/ollama"
LOG_FILE="$SCRIPT_DIR/pull_models.log"

echo "=== Model Download Started at $(date) ===" > "$LOG_FILE"

# Start Ollama serve if not running
if ! curl -s http://localhost:11434 >/dev/null 2>&1; then
    echo "Starting Ollama server..." >> "$LOG_FILE"
    "$OLLAMA_BIN" serve > "$SCRIPT_DIR/bin/ollama.log" 2>&1 &
    sleep 5
fi

MODELS=("llama3:8b" "deepseek-r1:14b" "qwen2.5-coder:14b" "gemma2:9b" "phi4")

for model in "${MODELS[@]}"; do
    echo "Pulling $model..." >> "$LOG_FILE"
    if "$OLLAMA_BIN" pull "$model" >> "$LOG_FILE" 2>&1; then
        echo "Successfully pulled $model" >> "$LOG_FILE"
    else
        echo "Failed to pull $model" >> "$LOG_FILE"
    fi
done

echo "=== All Downloads Completed at $(date) ===" >> "$LOG_FILE"
