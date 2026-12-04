#!/usr/bin/env bash
# Usage: B WORKLOAD REP [RATE=inf] [CLIENT_LIMIT=8|none] [MODE=graph]
set -euo pipefail
cd "$(dirname "$0")/.."
budget=${1:?budget required}
workload=${2:?short, long, or mixed required}
rep=${3:?repeat number required}
rate=${4:-inf}
limit=${5:-8}
mode=${6:-graph}
case "$budget" in 256|512|1024|2048) ;; *) exit 2;; esac
case "$workload" in short|long|mixed) ;; *) exit 2;; esac
case "$mode" in graph|eager) ;; *) exit 2;; esac
[[ "$rep" =~ ^[0-9]+$ ]] || exit 2
[[ "$rate" == inf || "$rate" =~ ^[0-9]+([.][0-9]+)?$ ]] || exit 2
if [[ "$rate" != inf ]]; then
  python -c 'import sys; assert float(sys.argv[1]) > 0, "request rate must be positive"' "$rate"
fi
[[ "$limit" == none || "$limit" =~ ^[1-9][0-9]*$ ]] || exit 2
data_dir=${W13_DATA_DIR:-data/core}
model=${W13_MODEL:-/mnt/d/models/Qwen2.5-1.5B-Instruct}
dataset="$data_dir/$workload.jsonl"
test -f "$dataset"
run="results/b${budget}_${workload}_r${rep}_q${rate}_c${limit}_${mode}_$(date +%Y%m%d_%H%M%S)_$$"
mkdir -p "$run"
curl -fsS http://127.0.0.1:8013/health > "$run/health.txt"
curl -fsS http://127.0.0.1:8013/v1/models > "$run/models.json"
cp "$dataset" "$run/workload.jsonl"
sha256sum "$run/workload.jsonl" > "$run/workload.sha256"
args=(vllm bench serve --backend openai --endpoint /v1/completions
  --host 127.0.0.1 --port 8013 --model "w13-b${budget}-${mode}"
  --tokenizer "$model" --dataset-name custom --dataset-path "$dataset"
  --custom-output-len -1 --skip-chat-template --disable-shuffle
  --num-prompts 200 --num-warmups 10 --no-oversample
  --request-rate "$rate" --seed 42 --temperature 0 --ignore-eos
  --percentile-metrics ttft,tpot,itl,e2el --metric-percentiles 50,95,99
  --save-result --save-detailed --result-dir "$run" --result-filename result.json)
if [[ "$limit" != none ]]; then args+=(--max-concurrency "$limit"); fi
printf '%q ' "${args[@]}" > "$run/command.txt"
printf '\n' >> "$run/command.txt"
curl -fsS http://127.0.0.1:8013/metrics > "$run/metrics-before.txt"
nvidia-smi > "$run/gpu-before.txt"
"${args[@]}" 2>&1 | tee "$run/console.txt"
nvidia-smi > "$run/gpu-after.txt"
curl -fsS http://127.0.0.1:8013/metrics > "$run/metrics-after.txt"
python scripts/w13_lab.py summarize "$run/result.json" \
  --dataset "$run/workload.jsonl" > "$run/summary.json"
echo "Saved: $run"
