#!/usr/bin/env bash
# ============================================================
# ReJob — macOS / Linux 一键初始化脚本
# 用法:
#   bash install.sh           # 初始化本地运行环境（若已克隆到 ~/.gemini/config/plugins/rejob 则直接生效）
#   bash install.sh --plugin  # 同时安装为 Antigravity 全局插件
# ============================================================
set -e

INSTALL_PLUGIN=0
for arg in "$@"; do
  if [ "$arg" = "--plugin" ]; then
    INSTALL_PLUGIN=1
  fi
done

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

if [ "$INSTALL_PLUGIN" -eq 1 ]; then
  echo "[Optional] Installing as Antigravity global plugin..."
  PLUGIN_DST="$HOME/.gemini/config/plugins/rejob"
  mkdir -p "$(dirname "$PLUGIN_DST")"
  if [ "$SCRIPT_DIR" = "$PLUGIN_DST" ]; then
    echo "  Already inside Antigravity global plugins directory ($PLUGIN_DST)."
  else
    mkdir -p "$PLUGIN_DST/skills/rejob/references" "$PLUGIN_DST/assets" "$PLUGIN_DST/scripts"
    cp plugin.json "$PLUGIN_DST/plugin.json"
    cp assets/logo.svg "$PLUGIN_DST/assets/logo.svg"
    cp skills/rejob/SKILL.md "$PLUGIN_DST/skills/rejob/SKILL.md"
    cp -r skills/rejob/references/* "$PLUGIN_DST/skills/rejob/references/"
    cp -r scripts/* "$PLUGIN_DST/scripts/"
    cp README.md LICENSE config.yaml profile.example.yaml requirements.txt "$PLUGIN_DST/"
    echo "  Installed to: $PLUGIN_DST"
  fi
  echo ""
fi

echo "[4/4] Setup complete!"
echo "  Open this folder in Antigravity (or enable the global ReJob plugin) and say:"
echo "  - 「用 rejob 帮我在 XX 城市找 XX 岗位」"
echo "  - 「帮我用天眼查/企查查查一下 XX 公司靠不靠谱」"
echo "  - 「我约了 XX 公司 XX 岗位面试，该怎么准备、会问什么问题？」"
