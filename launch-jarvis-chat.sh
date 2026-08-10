#!/bin/bash
# Try to find a terminal and run the local jarvis chat python script
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"

# Start local Ollama server if not already running
OLLAMA_BIN="$SCRIPT_DIR/bin/bin/ollama"
if [ -f "$OLLAMA_BIN" ]; then
    if ! curl -s http://localhost:11434 >/dev/null 2>&1; then
        echo "Starting local Ollama server..."
        "$OLLAMA_BIN" serve >/dev/null 2>&1 &
        # Wait up to 10 seconds for the server to spin up
        for i in {1..10}; do
            if curl -s http://localhost:11434 >/dev/null 2>&1; then
                break
            fi
            sleep 1
        done
    fi
fi

for term in ptyxis xfce4-terminal qterminal gnome-terminal konsole alacritty kitty xterm; do
    if command -v $term >/dev/null 2>&1; then
        if [ "$term" = "gnome-terminal" ] || [ "$term" = "ptyxis" ]; then
            $term -- python3 "$SCRIPT_DIR/jarvis_chat.py"
        else
            $term -e "python3 $SCRIPT_DIR/jarvis_chat.py"
        fi
        exit 0
    fi
done
