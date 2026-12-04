#!/usr/bin/env bash
# Start one foreground W13 server. Stop it with Ctrl+C in this terminal.
set -euo pipefail
cd "$(dirname "$0")/.."
budget=${1:-512}
mode=${2:-graph}
case "$budget" in 256|512|1024|2048) ;; *) echo 'budget: 256/512/1024/2048' >&2; exit 2;; esac
case "$mode" in graph|eager) ;; *) echo 'mode: graph/eager' >&2; exit 2;; esac
# A process may own the port while /health is still unavailable.
# Fail before loading model weights; never terminate an existing process.
python - <<'PY'
import socket
with socket.socket() as sock:
    try:
        sock.bind(('127.0.0.1', 8013))
    except OSError as exc:
        raise SystemExit(f'Port 8013 is unavailable: {exc}. Check the existing service first.')
PY
model=${W13_MODEL:-/mnt/d/models/Qwen2.5-1.5B-Instruct}
run="artifacts/server_b${budget}_${mode}_$(date +%Y%m%d_%H%M%S)_$$"
mkdir -p "$run"
args=(vllm serve "$model" --served-model-name "w13-b${budget}-${mode}"
  --host 127.0.0.1 --port 8013 --dtype float16
  --max-model-len 2048 --max-num-seqs 8
  --max-num-batched-tokens "$budget" --gpu-memory-utilization 0.70
  --enable-chunked-prefill --no-enable-prefix-caching
  --no-async-scheduling --generation-config vllm
  --disable-uvicorn-access-log --seed 42)
if [[ "$mode" == eager ]]; then args+=(--enforce-eager); fi
printf '%q ' "${args[@]}" > "$run/command.txt"
printf '\n' >> "$run/command.txt"
python -m pip freeze > "$run/packages.txt"
nvidia-smi > "$run/gpu-before.txt"
echo "Server evidence directory: $run"
echo 'Wait for application startup complete before benchmarking.'
"${args[@]}" 2>&1 | tee "$run/server.log"
