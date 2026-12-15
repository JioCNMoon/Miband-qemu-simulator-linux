#!/bin/bash
# 端到端引导验证：用本仓库打包的 qemu-system-arm 引导 p67cn（小米手环 10 Pro）固件。
# 证明 QEMU 核心能真正加载 BES 固件、初始化 flash/NAND、跑到 NuttX console 并输出日志。
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"          # 仓库根（mirage-linux-port 的上一级）
QEMU="$HERE/../bin/qemu-system-arm"

# 固件不在公开仓库内（.gitignore 忽略 models/*/firmware/），按优先级自动搜索：
#   1) 命令行第 1 个参数
#   2) 环境变量 VELA_AP
#   3) 常见本地位置
find_firmware() {
    local p
    if [[ $# -ge 1 && -n "${1:-}" ]]; then
        [[ -f "$1" ]] && { printf '%s' "$1"; return 0; }
        echo "提示：指定的固件 $1 不存在，尝试自动搜索…" >&2
    fi
    [[ -n "${VELA_AP:-}" && -f "${VELA_AP}" ]] && { printf '%s' "$VELA_AP"; return 0; }
    for p in \
        "$ROOT/models/band10pro/firmware/vela_ap.bin" \
        "$ROOT/firmware/band10pro/vela_ap.bin" \
        "$ROOT/firmware/band10pro/vela_ap_p67cn.bin" \
        "$HERE/vela_ap.bin"; do
        [[ -f "$p" ]] && { printf '%s' "$p"; return 0; }
    done
    return 1
}

if ! AP=$(find_firmware "${1:-}"); then
    cat >&2 <<'EOF'
错误：找不到 p67cn 固件 vela_ap.bin（原厂固件不在本公开仓库分发）。
请用以下任一方式提供：
  1) 作为参数：   ./boot-p67.sh /路径/vela_ap.bin
  2) 环境变量：   VELA_AP=/路径/vela_ap.bin ./boot-p67.sh
  3) 放到仓库：   models/band10pro/firmware/vela_ap.bin（该目录已被 .gitignore 忽略）
固件可从 MiWear Firmware Archives 等渠道合法获取，对应 p67cn / 3.101.043 版本。
EOF
    exit 1
fi

WORK="$HERE/.run"
mkdir -p "$WORK"
# p67 profile: NOR 16MB；NAND 4096 blocks × 64 pages × (2048+64 OOB) = 528MB
[ -f "$WORK/nor.img" ]  || truncate -s $((16*1024*1024)) "$WORK/nor.img"
[ -f "$WORK/nand.img" ] || truncate -s $((4096*64*(2048+64))) "$WORK/nand.img"

echo "引导 p67（best1503）: $AP"
echo "QEMU: $("$QEMU" --version | head -1)"
echo "---- 串口日志（console = UART2）开始，Ctrl-C / ${BOOT_SECS:-20} 秒后结束 ----"

# p67 的 consoleUART=2，故前两个 -serial 丢弃、第三个接 stdio。
timeout "${BOOT_SECS:-20}" "$QEMU" \
  -M miwear,profile=p67,flash-image="$WORK/nor.img",nand-image="$WORK/nand.img" \
  -kernel "$AP" \
  -display none -monitor none -no-reboot \
  -serial file:"$WORK/uart0.log" \
  -serial file:"$WORK/uart1.log" \
  -serial stdio 2>&1

echo "---- 结束。其他串口日志：$WORK/uart0.log / uart1.log ----"
