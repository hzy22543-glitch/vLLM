#!/usr/bin/env bash
# Start one local APC condition. Run from the repository root.
# 参数错误及关键命令失败时尽早停止；pipefail 防止服务失败被后面的 tee 成功掩盖。
set -euo pipefail
mode="${1:?Usage: bash scripts/serve.sh on|off /absolute/model/path}"
model_path="${2:?Provide an existing local Qwen2.5-1.5B-Instruct directory}"
# 第一个位置参数选缓存模式，第二个位置参数是模型路径；这里只接受 on/off。
case "$mode" in
  on) apc_flag=--enable-prefix-caching ;;
  off) apc_flag=--no-enable-prefix-caching ;;
  *) echo "Mode must be on or off" >&2; exit 2 ;;
esac
if [[ ! -d "$model_path" ]]; then
  echo "Model directory does not exist: $model_path" >&2
  exit 2
fi
mkdir -p runs/service-logs
# 每次启动用 UTC 时间构造新日志名；命令替换 $(...) 的结果会嵌入路径。
log_file="runs/service-logs/${mode}-$(date -u +%Y%m%dT%H%M%S%N).log"
echo "Saving server log: $log_file"
# 仅本次命令启用实验诊断接口；绑定 127.0.0.1。本脚本会一直占用前台运行服务。
# 行末反斜杠续行；2>&1 合并普通/错误输出，tee 同时显示并保存日志。
VLLM_SERVER_DEV_MODE=1 vllm serve "$model_path" \
  --host 127.0.0.1 --port 8000 --dtype half \
  --gpu-memory-utilization 0.85 --max-model-len 4096 \
  --max-num-seqs 256 --max-num-batched-tokens 2048 --enable-chunked-prefill \
  --seed 42 --generation-config vllm "$apc_flag" 2>&1 | tee "$log_file"
