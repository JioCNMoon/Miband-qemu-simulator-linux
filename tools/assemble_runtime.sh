#!/usr/bin/env bash
# 组装运行目录与全新 Flash 镜像（Linux 版）。
# 从已编译的核心 + 仓库固件 + 出厂配置，生成全新的运行目录。
# 用法：./tools/assemble_runtime.sh [--model all|band11|band10pro] [--build-root DIR] [--output DIR]
set -euo pipefail
ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
PYTHON=${PYTHON:-python3}
MODEL=all
BUILD_ROOT="$ROOT/.build"
OUTPUT="$ROOT/dist/linux"

usage() {
  cat <<EOF
用法: $0 [选项]
  --model NAME        all / band11 / band10pro (默认 all)
  --build-root DIR    编译输出目录 (默认 ./.build)
  --output DIR        运行目录输出位置 (默认 ./dist/linux，须为新建目录)
  --factory-band11 P  可选的私人 factory.prop
  --factory-band10pro P
  -h, --help
EOF
}

extra=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --model) MODEL=$2; shift 2 ;;
    --build-root) BUILD_ROOT=$2; shift 2 ;;
    --output) OUTPUT=$2; shift 2 ;;
    --factory-band11|--factory-band10pro) extra+=("$1" "$2"); shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) printf '未知参数: %s\n' "$1" >&2; usage; exit 2 ;;
  esac
done

# 前置依赖检查
"$PYTHON" -c 'import littlefs, tkinter' 2>/dev/null || {
  printf '缺少 Python 运行依赖 littlefs / tkinter。请执行：pip3 install littlefs-python==0.19.0，并安装 python3-tk。\n' >&2
  exit 1
}

exec "$PYTHON" -B "$ROOT/tools/assemble_runtime.py" \
  --model "$MODEL" --build-root "$BUILD_ROOT" --output "$OUTPUT" "${extra[@]}"
