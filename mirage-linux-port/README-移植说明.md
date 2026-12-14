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
- QEMU 可由 Mirage 自动定位（run.sh 已把它加进 PATH 并设 `MIRAGE_QEMU`），也可在 Settings 里手动指定 `qemu-system-arm` 路径。
- 固件包需自行从 MiWear Firmware Archives 获取（Mirage 不内置固件）；我们之前下载过的 p67cn 固件在资料库/工作区历史产物里。

## 六、范围与边界（如实说明）

- **已交付**：两个核心二进制 + 资源 + 一键启动脚本 + 可复现构建步骤，且实测能在 Linux 启动。
- **未做端到端的固件启动验证**：让 Mirage 驱动 qemu 真正引导一份固件、点图标、抓日志，需要固件包 + QMP/VNC 联调。这属于使用层面，不是移植本身；GUI 与 QEMU 两个组件各自都已编译并单独验证。
- **companion core（AstroBoxBridge / Rust）在 Linux 被有意排除**：`Package.swift` 注释说明 Linux 缺 CEF runtime，因此 Apps 页的快应用/表盘管理在 Linux 版不可用（`AppsTab.swift` 有明确提示）。这是上游设计取舍，非移植缺陷。如需该功能，要另行移植 CEF + companion core。
- 两处 bug 修复是让 main 分支能编译/测试通过的最小改动；上游若后续修正，可回滚我们的 `.bak` 并用官方版本。
