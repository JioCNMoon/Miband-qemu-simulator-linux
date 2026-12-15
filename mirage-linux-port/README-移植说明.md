# Mirage + qemu-miwear 移植到 Linux — 交付说明

日期：2026-12-14　｜　目标：把 Mirage（GUI 管理器）与 qemu-miwear（QEMU 核心）在 Linux 上编译并跑起来。

## 一、结论：移植成功，已实测启动

| 组件 | 结果 | 产物 |
|---|---|---|
| **qemu-miwear**（C / QEMU 11.1.2 fork，分支 `dp-1700-exp`） | ✅ 编译成功 | `bin/qemu-system-arm`（33MB，支持 `miwear`/`best1700` 机器） |
| **Mirage GTK 版**（SwiftCrossUI + GtkBackend） | ✅ 编译成功 | `bin/Mirage`（47MB ELF） |
| **运行验证** | ✅ 虚拟显示下持续运行无崩溃 | xvfb 跑 8 秒，只有无害的 EGL 软渲染警告 |
| MirageKit 单元测试 | ✅ 23/23 全绿 | — |

## 二、关键发现：上游自带 Linux 路径

Mirage 并非只有 macOS 版。`Package.swift` 里有一套完整的跨平台前端：
- **macOS 发货版**：SwiftUI（`Mirage.xcodeproj`，17 个 SwiftUI + 4 个 AppKit 文件，Linux 无法用）
- **跨平台版**：SwiftCrossUI，Windows 走 WinUIBackend、**Linux 走 GtkBackend**（`CrossApp/Sources` + `App/Model`）
- 官方 CI 的 `linux` job 就是：`ubuntu-24.04` + `libgtk-4-dev` + Swift 6.1 → `swift build --product Mirage`

所以移植不是重写 GUI，而是**打通官方 Linux 构建链并修掉上游的编译缺陷**。本机恰好就是 Ubuntu 24.04，与 CI 一致。

## 三、动手前需要修的两个上游 bug（与 Linux 无关，main 分支本身是坏的）

| # | 文件 | 问题 | 修复 |
|---|---|---|---|
| 1 | `Packages/MirageKit/.../Runtime/DeviceSession.swift:164-166` | 把已连接的 `ConsoleConnection?`/`VNCClient?` 传给要 `DeviceEndpoints` 的 `attachConsole`/`attachScreen` → 编译报错（所有平台都会犯） | 改为传 `plan.endpoints` 并 `await`；删掉多余的手动 connect |
| 2 | `Packages/MirageKit/Tests/.../DeviceSessionLaunchTests.swift:328` | 断言期望 `-vnc` 值无后缀，但 `LaunchPlan.swift` 实际加了 `,share=force-shared` → 测试失败 | 断言同步为带 `share=force-shared` |

两处改前原文件都备份为同目录 `*.swift.bak`，改动副本也放在 `share/` 供查阅。这两个是 upstream 代码/测试不同步，不是移植引入的。

## 四、构建环境（本机已装好，可复现）

```
系统          Ubuntu 24.04.5 LTS（与官方 CI 一致）
Swift         6.1 RELEASE  → /opt/swift-6.1（swift.org 官方 tar，840MB）
系统依赖       libgtk-4-dev(4.14.5) / libglib2.0-dev(2.80) / libpixman-1-dev(0.42)
              meson(1.3.2) / ninja(1.11.1) / pkg-config / gettext / rsync
验证工具       xvfb（无头 GUI 启动验证）
```

复现命令：
```bash
# QEMU
cd qemu-miwear && mkdir build-linux && cd build-linux
../configure --target-list=arm-softmmu --without-default-features \
  --enable-system --enable-tcg --enable-vnc --enable-pixman \
  --disable-werror --disable-debug-info --enable-strip
ninja -j$(nproc) qemu-system-arm

# Mirage
export PATH=/opt/swift-6.1/usr/bin:$PATH
export LD_LIBRARY_PATH=/opt/swift-6.1/usr/lib/swift/linux
cd Mirage
swift test --package-path Packages/MirageKit   # 需先做上述两处修复
swift build --product Mirage
```

## 五、怎么用

```bash
# 有图形桌面：直接运行
./mirage-linux-port/run.sh

# 无显示器（服务器/SSH）：用虚拟显示
xvfb-run -a ./mirage-linux-port/run.sh
```

- Mirage 是固件/模拟器管理器：新建设备 → 选 Profile（含 Smart Band 10 Pro / Watch S5 等）→ 导入官方固件包 → 启动 → VNC 看屏幕、QMP/NSH 调试。
- **UI 布局修复（2026-12-15）**：侧边栏原先三个并排按钮在 GTK4 下被挤压成竖排单字（"Fir-mwa-re…"）。改为对齐 macOS 原版——一个 "New Device" 按钮 + 一个 "Filter" 菜单（内含 Firmware Archives / Device Profiles），文字显示正常。源码快照见 `share/HubView.swift`。
- QEMU 可由 Mirage 自动定位（run.sh 已把它加进 PATH 并设 `MIRAGE_QEMU`），也可在 Settings 里手动指定 `qemu-system-arm` 路径。
- 固件包需自行从 MiWear Firmware Archives 获取（Mirage 不内置固件）；我们之前下载过的 p67cn 固件在资料库/工作区历史产物里。

## 六、补齐进度（第二轮）

用户要求补齐两点，逐项交代结果：

### 6.1 端到端固件引导 —— ✅ 已验证

`e2e/boot-p67.sh` 用本仓库的 `qemu-system-arm` 引导 p67cn（手环 10 Pro）固件，实测成功跑到
NuttX console，输出真实启动日志（`e2e/boot-sample.log`）：

```
system power on....  CHIP=best1503  KERNEL=NUTTX
bes_chip_flash_init / FLASH_ID / disk_info / 分区表 bl2/ap/nv
sys freq calc : 2880000000 → 3692000000
```

用法：`cd e2e && ./boot-p67.sh [可选的vela_ap.bin路径]`（默认取本仓库
`models/band10pro/firmware/vela_ap.bin`）。这证明 QEMU 核心能真正加载 BES 固件并引导。
（注：空白 NAND 镜像会刷 bad-block 日志，属预期；用真实资源镜像即无。）

### 6.2 Companion core（AstroBoxBridge + CEF）—— ✅ 已修复，运行时可用

- **编译 + 运行时均成功**（2026-12-14）：`companion/build-companion-linux.sh` 可复现地在 Linux
  完整编译 companion core（`libmirage_astrobox.a` 211MB，含 CEF 150），链入 Mirage 后
  实测 GUI 正常启动无 GTK 崩溃，`mab_init`/`mab_call("status")` 运行时返回正常。详见 `companion/README.md`。
- **此前"不可启用"结论已被证伪**：真正的崩溃根因不是 CEF（其 `DT_NEEDED` 不含 GTK3，且内置 GTK4
  后端），而是 `Package.swift` 显式链接了 `-lgtk-3/-lwebkit2gtk`，把 GTK3 拖进 GTK4 进程。
  修复为删除这些标志 + 加 `--gc-sections`/`--unresolved-symbols=ignore-in-object-files` 丢弃静态库里的
  死代码 GTK3 符号；另修正 host 条件（误加 `.windows` 导致 WinUI 头文件缺失）。
- `Package.swift` 有可选开关 `MIRAGE_LINUX_COMPANION=1`；默认二进制仍是稳定版（纯 GTK4，不含 companion）。
  companion 版需本地构建（`libcef.so` strip 后约 249MB > GitHub 100MB 限制，不入库）。

## 七、范围与边界（如实说明）

- **已交付**：两个核心二进制 + 资源 + 一键启动脚本 + 可复现构建步骤，GUI 实测能启动，QEMU 实测能端到端引导 p67 固件。
- **未做「Mirage GUI 驱动 QEMU 点图标」的完整人工联调**：这需要在 X11/VNC 里操作 GUI，属使用层面；但两个组件各自及 QEMU 引导均已验证。
- **companion core 默认不含**：稳定版二进制不含 companion（双击即用）；companion 已修复且运行时可用，
  但需本地构建（CEF runtime 体积超限，见 6.2）。
- 两处 bug 修复是让 main 分支能编译/测试通过的最小改动；上游若后续修正，可回滚我们的 `.bak` 并用官方版本。
