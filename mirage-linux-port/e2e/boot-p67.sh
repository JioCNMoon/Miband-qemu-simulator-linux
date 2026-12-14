#!/bin/bash
# 端到端引导验证：用本仓库打包的 qemu-system-arm 引导 p67cn（小米手环 10 Pro）固件。
# 证明 QEMU 核心能真正加载 BES 固件、初始化 flash/NAND、跑到 NuttX console 并输出日志。
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"          # 仓库根（mirage-linux-port 的上一级）
QEMU="$HERE/../bin/qemu-system-arm"

# vela_ap.bin：优先用本仓库 models/band10pro/firmware 下自带的，可用第 1 个参数覆盖
AP="${1:-$ROOT/models/band10pro/firmware/vela_ap.bin}"
if [ ! -f "$AP" ]; then
    echo "错误：找不到 AP 固件 $AP（可传第 1 个参数指定 vela_ap.bin）" >&2
    exit 1
fi

WORK="$HERE/.run"
mkdir -p "$WORK"
# p67 profile: NOR 16MB；NAND 4096 blocks × 64 pages × (2048+64 OOB) = 528MB
[ -f "$WORK/nor.img" ]  || truncate -s $((16*1024*1024)) "$WORK/nor.img"
[ -f "$WORK/nand.img" ] || truncate -s $((4096*64*(2048+64))) "$WORK/nand.img"

echo "引导 p67（best1503）: $AP"
echo "QEMU: $("$QEMU" --version | head -1)"
echo "---- 串口日志（console = UART2）开始，Ctrl-C / 20 秒后结束 ----"

# p67 的 consoleUART=2，故前两个 -serial 丢弃、第三个接 stdio。
timeout "${BOOT_SECS:-20}" "$QEMU" \
  -M miwear,profile=p67,flash-image="$WORK/nor.img",nand-image="$WORK/nand.img" \
  -kernel "$AP" \
  -display none -monitor none -no-reboot \
  -serial file:"$WORK/uart0.log" \
  -serial file:"$WORK/uart1.log" \
  -serial stdio 2>&1

echo "---- 结束。其他串口日志：$WORK/uart0.log / uart1.log ----"
