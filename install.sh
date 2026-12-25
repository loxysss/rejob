#!/usr/bin/env bash
# ============================================================
# ReJob — macOS / Linux 一键初始化脚本
# 用法: bash install.sh
# ============================================================
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_BIN="python3"
if ! command -v python3 >/dev/null 2>&1; then
  PYTHON_BIN="python"
fi

echo "=========================================="
echo "  ReJob — Setup"
echo "=========================================="
echo ""

echo "[1/4] Installing Python dependencies..."
"$PYTHON_BIN" -m pip install -r requirements.txt -q
echo "  Done."
echo ""

echo "[2/4] Initializing local data directories..."
mkdir -p data/position/raw/evidence data/position/processed data/position/output
mkdir -p data/enterprise/raw/qualification_lists data/enterprise/processed data/enterprise/output
mkdir -p data/vet/evidence data/interview
if [ ! -f "data/profile.yaml" ] && [ -f "profile.example.yaml" ]; then
  cp profile.example.yaml data/profile.yaml
  echo "  Created data/profile.yaml from profile.example.yaml (gitignored)."
fi
echo "  Done."
echo ""

echo "[3/4] Running 5-pipeline self-test..."
"$PYTHON_BIN" scripts/pipeline/pipeline.py self-test
echo ""

echo "[4/4] Setup complete!"
echo "  Open this folder in Antigravity or Claude Code and say:"
echo "  - 「用 rejob 帮我在 XX 城市找 XX 岗位」"
echo "  - 「帮我用天眼查/企查查查一下 XX 公司靠不靠谱」"
echo "  - 「我约了 XX 公司 XX 岗位面试，该怎么准备、会问什么问题？」"
