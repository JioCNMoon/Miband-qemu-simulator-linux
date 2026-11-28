#!/usr/bin/env bash
# 编译单个型号的 QEMU 核心（Linux 原生工具链）。
# 由 build.sh 调用，也可单独运行：
#   QEMU_BUILD_ROOT=/path/to/build bash tools/build-qemu.sh band11
set -euo pipefail
MODEL=${1:?Usage: bash tools/build-qemu.sh band11|band10pro}
case "$MODEL" in band11|band10pro) ;; *) exit 2 ;; esac
PROJECT_ROOT=$(cd "${BASH_SOURCE[0]%/*}/.." && pwd)
COMPILE_ROOT=${QEMU_BUILD_ROOT:-$PROJECT_ROOT/.build/$MODEL}
PYTHON=${PYTHON:-python3}

for dep in gcc g++ "$PYTHON" ninja pkg-config; do
  command -v "$dep" >/dev/null || { printf '缺少构建依赖: %s\n' "$dep" >&2; exit 1; }
done

mkdir -p "$COMPILE_ROOT/build" "$COMPILE_ROOT/tmp"
export TMPDIR="$COMPILE_ROOT/tmp"

if [[ ! -d "$COMPILE_ROOT/qemu" ]]; then
  "$PYTHON" "$PROJECT_ROOT/tools/prepare_source.py" --model "$MODEL" \
    --output "$COMPILE_ROOT/qemu"
fi
cd "$COMPILE_ROOT/build"
if [[ ! -f build.ninja ]]; then
  if [[ "$MODEL" == band11 ]]; then
    "$COMPILE_ROOT/qemu/configure" --cc=gcc --cxx=g++ --target-list=arm-softmmu \
      --with-devices-arm=q66 \
      --without-default-devices --without-default-features --enable-tcg --enable-sdl \
      --enable-vnc --enable-pixman --disable-rust --disable-tools --disable-docs \
      --disable-tests --disable-install-blobs --enable-hmp
  else
    # 与 band11 一致使用 --without-default-features：交付的源码归档未包含
    # linux-headers / standard-headers 子模块（Windows 构建不需要），
    # 而 Linux 默认的 vhost-user/vduse 等功能依赖这些头文件。
    # 模拟器只需要 TCG + SDL + pixman，其余特性一律关闭。
    "$COMPILE_ROOT/qemu/configure" --cc=gcc --cxx=g++ --target-list=arm-softmmu \
      --without-default-devices --without-default-features \
      --enable-tcg --enable-sdl --enable-pixman \
      --disable-docs --disable-tools --disable-user \
      --disable-guest-agent --disable-slirp --disable-gtk --disable-curses \
      --disable-opengl --disable-virglrenderer --disable-spice --disable-gnutls \
      --disable-capstone --disable-libnfs --disable-libiscsi --disable-rbd \
      --disable-xen --disable-kvm --disable-werror --disable-rust \
      --disable-vhost-user --disable-vhost-user-blk-server --disable-vhost-crypto
  fi
fi
if [[ "${CONFIGURE_ONLY:-0}" == 1 ]]; then
  printf '已配置: %s\n' "$COMPILE_ROOT/build"
  exit 0
fi
ninja -j"${BUILD_JOBS:-4}" qemu-system-arm
printf '已编译: %s\n' "$COMPILE_ROOT/build/qemu-system-arm"
