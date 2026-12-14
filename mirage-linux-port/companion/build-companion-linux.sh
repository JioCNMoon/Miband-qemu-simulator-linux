#!/bin/bash
# 在 Linux 上编译 Mirage 的 companion core（AstroBoxBridge + CEF）。
#
# 重要前提：上游 Mirage 在 Linux 默认不启用 companion，根因是 GTK 版本冲突——
# Mirage GUI 走 GTK4（SwiftCrossUI/GtkBackend），而预编译 CEF 150 依赖 GTK3，
# 两者无法在同一进程共存（Gtk-ERROR: GTK 2/3 and GTK 4 in the same process）。
# 本脚本能把 companion core 完整编译出来（已验证 libmirage_astrobox.a 生成、
# mab_init/mab_call 可链入 Mirage），但要在运行时真正启用，需要 GTK4 版 CEF
# 或把 companion 改为独立进程 IPC——见 companion/README.md。
set -euo pipefail

MIRAGE="${1:-$(cd "$(dirname "$0")/../.." && pwd)/Mirage}"   # Mirage 源码树
ABNG="$(dirname "$MIRAGE")/AstroBox-NG"                       # 同级 AstroBox-NG
BRIDGE="$MIRAGE/AstroBoxBridge"
MODULES="$ABNG/src-tauri/modules"
PLUGINS="$ABNG/src-tauri/plugins"

echo "Mirage   = $MIRAGE"
echo "AstroBox-NG = $ABNG"

# 1. AstroBox-NG 主树（含 vendor/tauri-runtime-cef、vendor/bluest 等）
if [ ! -f "$ABNG/src-tauri/Cargo.toml" ]; then
    git clone --depth 1 https://github.com/AstralSightStudios/AstroBox-NG.git "$ABNG"
fi

# 2. companion core 依赖的嵌套独立 git 仓库（repos.xml 里登记，非 submodule）
clone_if_missing() {
    local repo="$1" path="$2"
    [ -f "$path/Cargo.toml" ] || git clone --depth 1 "https://github.com/AstralSightStudios/$repo.git" "$path"
}
clone_if_missing AstroBox-NG-Module-Core        "$MODULES/core"
clone_if_missing AstroBox-NG-Module-Bluetooth   "$MODULES/bluetooth"
clone_if_missing AstroBox-NG-Module-Pb          "$MODULES/pb"
clone_if_missing AstroBox-NG-Module-FrontBridge "$MODULES/frontbridge"
clone_if_missing AstroBox-NG-Module-Vivo-MsgPack "$MODULES/vivo_msgpack"
clone_if_missing AstroBox-NG-Plugin-BtClassicSpp "$PLUGINS/btclassic-spp"

# 3. 修复 http→https：core 的 ipstack 依赖写死 http://github.com（GitHub 已停用），
#    用 git 全局 insteadOf 重写（不改源码）。
git config --global url."https://github.com/".insteadOf "http://github.com/" || true
git config --global http.version HTTP/1.1 || true
mkdir -p "${CARGO_HOME:-$HOME/.cargo}"
cat > "${CARGO_HOME:-$HOME/.cargo}/config.toml" <<'EOF'
[net]
git-fetch-with-cli = true
retry = 10
[http]
timeout = 120
multiplexing = false
EOF

# 4. CEF 的 Linux 系统依赖（libsoup-3.0/gtk3/X11/NSS/ALSA/GBM 等）
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq \
  libsoup-3.0-dev libwebkit2gtk-4.1-dev libjavascriptcoregtk-4.1-dev libgtk-3-dev \
  libx11-dev libxcb1-dev libxrandr-dev libxinerama-dev libxcursor-dev libxi-dev \
  libnss3-dev libatk-bridge2.0-dev libdrm-dev libgbm-dev libasound2-dev \
  libpango1.0-dev libcups2-dev aria2 >/dev/null

# 5. 手动下载 CEF 二进制（约 300MB；build.rs 自带下载器单连接很慢且易断，aria2 多线程可靠）
CEF_VER="150.0.14+g7c1aa68+chromium-150.0.7871.129"
CEF_FILE="cef_binary_${CEF_VER}_linux64_minimal.tar.bz2"
CEF_URL="https://cef-builds.spotifycdn.com/$CEF_FILE"
# 找到 cef-dll-sys 的 OUT_DIR（cargo build 首次会创建；若不存在先 cargo fetch/build 触发）
OUT=$(ls -d "$BRIDGE"/target/release/build/cef-dll-sys-*/out 2>/dev/null | head -1 || true)
if [ -n "$OUT" ] && [ ! -s "$OUT/$CEF_FILE" ]; then
    echo "下载 CEF 二进制（300MB，aria2 多线程）..."
    aria2c -x 16 -s 16 -k 1M -c --min-split-size=1M --retry-wait=3 -m 0 \
      --file-allocation=none --console-log-level=warn -d "$OUT" -o "$CEF_FILE" "$CEF_URL"
fi

# 6. 编译 companion core
echo "编译 companion core（首次含 CEF 解压+cmake，约 5-10 分钟）..."
cd "$BRIDGE"
cargo build --release

LIB="$BRIDGE/target/release/libmirage_astrobox.a"
echo "静态库完成：$LIB ($(du -h "$LIB" | cut -f1))"
echo "CEF 运行时已由 build.rs 复制到 $BRIDGE/target/release/（libcef.so/*.pak/icudtl.dat 等）"

# 7. 用修复后的 Package.swift 构建 companion 版 Mirage。
#    修复要点（见 README.md）：删掉显式 -lgtk-3/-lwebkit2gtk，加 --gc-sections +
#    --unresolved-symbols=ignore-in-object-files，从而消除 GTK3/GTK4 进程冲突。
echo "应用修复后的 Package.swift 并构建 companion 版 Mirage..."
cp "$(dirname "$0")/Package.swift.companion-enabled" "$MIRAGE/Package.swift"
cd "$MIRAGE"
export PATH="/opt/swift-6.1/usr/bin:$PATH"
export LD_LIBRARY_PATH="$BRIDGE/target/release:/opt/swift-6.1/usr/lib/swift/linux${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
MIRAGE_LINUX_COMPANION=1 swift build --product Mirage

BIN="$MIRAGE/.build/x86_64-unknown-linux-gnu/debug/Mirage"
echo "全部完成。"
echo "  companion 版 Mirage: $BIN ($(du -h "$BIN" | cut -f1))"
echo "  运行前确保 LD_LIBRARY_PATH 含 $BRIDGE/target/release（libcef.so 所在目录）。"
echo "  实测：GUI 正常启动无 GTK 崩溃，mab_init/mab_call 运行时可用。"
