#!/usr/bin/env bash
# 记录当前终端实际使用的系统/GPU/Python/包版本；需要先激活预期环境。
set -e

echo "===== OS ====="
uname -a

echo "===== GPU ====="
nvidia-smi

echo "===== Python ====="
python --version

echo "===== vLLM ====="
python -m pip show vllm

echo "===== PyTorch ====="
# -c 把后面的字符串交给 Python 执行；它不是 Shell 自己识别 import。
python -c "import torch; print(torch.__version__); print(torch.version.cuda)"

echo "===== Transformers ====="
python -m pip show transformers