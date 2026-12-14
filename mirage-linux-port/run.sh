#!/bin/bash
# Mirage Linux 版一键启动脚本
# 移植产物目录：本脚本所在目录
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"

# Swift 6.1 运行时（从 swift.org 官方 tar 安装到 /opt/swift-6.1）
export PATH="/opt/swift-6.1/usr/bin:$PATH"
export LD_LIBRARY_PATH="/opt/swift-6.1/usr/lib/swift/linux${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"

# 让 Mirage 找到打包进来的 qemu-system-arm（Settings 里也可手动指定路径）
export PATH="$HERE/bin:$PATH"
export MIRAGE_QEMU="$HERE/bin/qemu-system-arm"

echo "Mirage Linux (GTK4) — $("$HERE/bin/qemu-system-arm" --version 2>/dev/null | head -1)"
exec "$HERE/bin/Mirage" "$@"
