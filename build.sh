#!/usr/bin/env bash
# Linux 构建入口：编译小米手环 QEMU 模拟器（band11 / band10pro）
# 用法：./build.sh [--model all|band11|band10pro] [--jobs N] [--build-root DIR] [--check-only]
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
MODEL=all
JOBS=""
BUILD_ROOT=""
CHECK_ONLY=0

usage() {
  cat <<EOF
用法: $0 [选项]
  --model,  -m NAME    编译型号: all / band11 / band10pro (默认 all)
  --jobs,   -j N       并行编译任务数 (默认 CPU 核心数)
  --build-root DIR     构建输出目录 (默认 ./build)
  --check-only         只检查构建依赖，不执行编译
  -h, --help           显示帮助
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --model|-m) MODEL=${2:?缺少 --model 参数}; shift 2 ;;
    --jobs|-j) JOBS=${2:?缺少 --jobs 参数}; shift 2 ;;
    --build-root) BUILD_ROOT=${2:?缺少 --build-root 参数}; shift 2 ;;
    --check-only) CHECK_ONLY=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) printf '未知参数: %s\n' "$1" >&2; usage; exit 2 ;;
  esac
done

case "$MODEL" in all|band11|band10pro) ;; *) printf '无效型号: %s\n' "$MODEL" >&2; exit 2 ;; esac
[[ -n "$JOBS" ]] || JOBS=$(nproc)
[[ -n "$BUILD_ROOT" ]] || BUILD_ROOT="$ROOT/.build"

missing=0
printf '检查构建工具...\n'
for dep in gcc g++ python3 python3-config ninja pkg-config; do
  if command -v "$dep" >/dev/null 2>&1; then
    printf '  [OK] %s\n' "$dep"
  else
    printf '  [缺失] %s\n' "$dep" >&2
    missing=1
  fi
done
printf '检查开发库 (pkg-config)...\n'
for lib in glib-2.0 pixman-1 sdl2 zlib libzstd; do
  if pkg-config --exists "$lib" 2>/dev/null; then
    printf '  [OK] %s %s\n' "$lib" "$(pkg-config --modversion "$lib")"
  else
    printf '  [缺失] %s  (Debian/Ubuntu: sudo apt install libsdl2-dev libfdt-dev libzstd-dev libglib2.0-dev zlib1g-dev libpixman-1-dev)\n' "$lib" >&2
    missing=1
  fi
done
# libfdt-dev 在 Debian/Ubuntu 不提供 .pc 文件，改为检查头文件与库
if [[ -f /usr/include/libfdt.h || -f /usr/include/dtc/libfdt/libfdt.h ]] && ldconfig -p 2>/dev/null | grep -q libfdt; then
  printf '  [OK] libfdt\n'
else
  printf '  [缺失] libfdt  (Debian/Ubuntu: sudo apt install libfdt-dev)\n' >&2
  missing=1
fi
if [[ $missing -ne 0 ]]; then
  printf '\n构建依赖不完整，请先安装缺失项。\n' >&2
  exit 1
fi
if [[ $CHECK_ONLY -eq 1 ]]; then
  printf '\n构建依赖检查通过。\n'
  exit 0
fi

if [[ "$MODEL" == all ]]; then
  selection=(band11 band10pro)
else
  selection=("$MODEL")
fi

for id in "${selection[@]}"; do
  printf '\n========== 编译 %s (jobs=%s) ==========\n' "$id" "$JOBS"
  BUILD_JOBS="$JOBS" QEMU_BUILD_ROOT="$BUILD_ROOT/$id" \
    bash "$ROOT/tools/build-qemu.sh" "$id"
done

printf '\n编译完成。产物: %s/<型号>/build/qemu-system-arm\n' "$BUILD_ROOT"
printf '接下来运行 ./tools/assemble_runtime.sh 生成运行目录与镜像。\n'
