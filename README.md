# Mi Band QEMU Simulator（Linux 移植版）

在 **Linux** 上运行小米手环原厂固件的 QEMU 模拟器源码工程，包含 11 NFC、10 Pro 两型号及参考固件。本项目是 [DDlhy/Miband-qemu-simulator](https://github.com/DDlhy/Miband-qemu-simulator) 的 Linux 移植：核心 QEMU 硬件模型代码保持原样，构建与运行适配层已从 Windows（MSYS2/PowerShell/WinUSB）改为 Linux 原生工具链（gcc + meson/ninja + Python3 + SDL2）。

| 型号 | 设备 / PID | 参考固件 | 屏幕 |
| --- | --- | --- | --- |
| `band11` | 11 NFC · `q66nfc` / `34835` | `4.100.139` | 212×520 |
| `band10pro` | 10 Pro · `p67cn` / `29598` | `3.101.043` | 336×480 |

> **已实测通过**（Ubuntu 24.04 / gcc 13 / Python 3.11）：两型号 QEMU 核心均编译成功（内置 `xiaomi-q66nfc`、`bes1503`），镜像组装成功，并已用仓库自带参考固件离线启动验证——11 NFC 约 1.4 秒渲染首帧，10 Pro 固件串口/MMIO 正常运行，两者均以退出码 0 正常停止。

## 快速开始

### 1. 安装依赖

```bash
sudo apt update
sudo apt install -y build-essential python3 python3-pip python3-tk \
  ninja-build pkg-config libglib2.0-dev libpixman-1-dev libsdl2-dev \
  libfdt-dev zlib1g-dev libzstd-dev
pip3 install littlefs-python==0.19.0
```

### 2. 编译核心

```bash
./build.sh --check-only        # 检查依赖
./build.sh --model all -j 4    # 编译两型号；也可只选 band11 / band10pro
```

产物在 `.build/<型号>/build/qemu-system-arm`（Linux ELF）。首次构建会展开固定版本 QEMU 源码并逐文件校验 SHA256。硬件代码在 `source/overlays/<型号>/`，改动后需换新的 build root。

### 3. 生成运行目录和镜像

```bash
./tools/assemble_runtime.sh --model all --output ./dist/linux
```

工具自动校验、合并仓库内的固件分卷，从文本配置重建出厂区并生成 Flash 镜像。11 NFC 生成 NOR + 用户 NAND + 资源 NAND；10 Pro 生成 NV/NOR 种子，首次启动创建 journal。**不会导入旧存档，不覆盖已存在的输出目录**；重新生成请换新的 `--output`。

### 4. 启动

```bash
cd dist/linux
./Launch.sh                    # 命令行交互选择型号/模式（推荐）
# 或
./Launch.sh --gui              # Tkinter 图形启动器（需 python3-tk）
./Launch.sh --model band11     # 直接启动指定型号
```

屏幕窗口用鼠标左键点击、按住拖动滑动；熄屏后快速双击唤醒。10 Pro 支持 `--rotation 90` 显示旋转。传感器控制面板可用 `./Launch.sh --model band11 --gui` 或 `python3 -B tools/sensor_panel.py --model band11` 打开（纯文本回退也可显示实时状态）。

停止：在运行器终端按 Ctrl+C，或另开终端执行 `python3 -B tools/simulator.py stop --model band11`。

## 与 Windows 原版的主要差异

| 项目 | Windows 原版 | Linux 移植版 |
| --- | --- | --- |
| 构建入口 | `build.cmd` + PowerShell | `build.sh`（bash） |
| 工具链 | MSYS2 UCRT64 + cygpath | 系统 gcc/g++ + meson/ninja（QEMU 自带 vendored meson） |
| 核心产物 | `qemu-system-arm.exe` + 一堆 DLL | `qemu-system-arm`（ELF，系统动态库） |
| Python 运行时 | embeddable CPython 3.11 ZIP | 系统 `python3` + `pip install littlefs-python` |
| 文件锁 | `msvcrt.locking` | `fcntl.flock` |
| 启动器 | `Launch.cmd` + WinForms `Launcher.ps1` | `Launch.sh` + `launch.py`（Tkinter 可选） |
| 传感器窗口 | PowerShell/WinForms + C# | `sensor_panel.py`（Tkinter，纯文本回退） |
| NAND 初始化 | `Initialize-NandData.ps1` | Python `_seed()` |
| 蓝牙直连 | WinUSB 独占 Intel 8087:0026 | 见下方限制说明 |

## 已知限制

- **原始 HCI 蓝牙直连**：原版依赖 Windows WinUSB + Intel `8087:0026` 专用固件独占控制器，Linux 上无法直接复用。离线模式（屏幕/触摸/传感器）完全可用，是推荐用法。蓝牙模式相关脚本已保留，但需按具体 Linux 蓝牙栈（BlueZ / HCI socket）另行适配。
- **麦克风/部分原生输入**：依赖 Windows `winmm`/`user32` 的后端在离线模式下不会被加载；Linux 上相应功能不可用。
- **GPU / 完整 NFC / 部分传感器算法**：与原版一致，尚不完整，详见 [MODELS.md](docs/MODELS.md)。

## 目录结构

```text
build.sh                       Linux 编译入口（新增）
tools/
  build-qemu.sh                单型号编译（Linux 改造）
  assemble_runtime.py/.sh      运行目录与镜像组装（Linux 改造）
  install_core.py              ELF 核心安装（替代 DLL 收集）
  launch.py / sensor_panel.py  Tkinter 启动器与传感器面板（新增）
  simulator.py                 进程监督（fcntl 改造）
models/                        两型号适配器与配置
shared/                        HCI、屏幕预览与公共 UI
source/overlays/<型号>/        型号硬件模型（未改动，跨平台）
vendor/                        固定版本 QEMU 公共源码归档
firmware/                      参考固件分卷与校验清单
docs/                          原始技术文档 + BUILD-LINUX.md
```

原 Windows 脚本（`build.cmd`、`Build.ps1`、`Launcher.ps1`、`*.ps1`、`*.cs`）均保留，便于对照。

## Mirage GUI 版（另一套入口）

除上面「源码自行编译」主线外，仓库还附带一套**已编译好二进制**的图形化管理器入口，位于 [`mirage-linux-port/`](mirage-linux-port/README-移植说明.md)。它把 [Mirage](https://github.com/AstralSightStudios/Mirage)（GUI 管理器，SwiftCrossUI/GtkBackend）和 qemu-miwear 核心（`dp-1700-exp` fork）的 Linux 构建产物打包在一起。

```bash
./mirage-linux-port/run.sh              # 启动 Mirage GUI（需本机 Swift 6.1 运行时，脚本会自动探测）
xvfb-run -a ./mirage-linux-port/run.sh  # 无显示器时用虚拟显示
cd mirage-linux-port/e2e && ./boot-p67.sh /路径/vela_ap.bin   # 命令行端到端引导 p67 固件验证
```

两套入口的关系：

| | 主线（本 README 主体） | `mirage-linux-port/` |
|---|---|---|
| QEMU 核心 | 由 `build.sh` 从 `source/overlays/` 源码编译（QEMU 11.1.2，`xiaomi-q66nfc`/`bes1503`） | 预编译 `bin/qemu-system-arm`（qemu-miwear fork，机器 `miwear`/`best1700`） |
| 使用方式 | `assemble_runtime.sh` + `Launch.sh`，命令行/Tkinter | Mirage GUI 管理设备/固件，或 `e2e/boot-p67.sh` 命令行引导 |
| 适合场景 | 从源码构建、改硬件模型 | 快速体验、GUI 管理、端到端引导验证 |

> 注意：`bin/Mirage` 动态链接 Swift 6.1 运行库，这些库**不随仓库分发**；`run.sh` 会按 `SWIFT_HOME` → PATH → 常见路径顺序自动探测，缺失时给出安装指引。原厂固件同样不在仓库内，`boot-p67.sh` 需传入本机固件路径。二进制以普通 Git 对象存储（非 LFS），仓库体积较大。详见 [移植说明](mirage-linux-port/README-移植说明.md)。

## 文档

[Linux 构建说明](docs/BUILD-LINUX.md) · [硬件能力](docs/MODELS.md) · [架构](docs/ARCHITECTURE.md) · [源码布局](docs/SOURCE_LAYOUT.md) · [验证](docs/VERIFICATION.md) · [Mirage 移植](mirage-linux-port/README-移植说明.md) · [组件许可证](NOTICE.md)

## 许可与固件

- **Linux 移植层**（本次新增/改造的脚本、启动器、传感器面板、文档）采用 **GPL-3.0-or-later**，详见 [PORT-LICENSE.md](PORT-LICENSE.md)。
- **上游 QEMU 与第三方组件**保留其原有许可证（根 [LICENSE](LICENSE) 为 QEMU GPLv2 文本，其余见 `LICENSES/` 与 [NOTICE.md](NOTICE.md)）。本仓库不构成对上游未确认贡献的新授权。
- **原厂固件**（AP / 资源 / OTA / BL2）权利归原厂所有，**不在本公开仓库分发**；`firmware/` 仅保留清单与 SHA256 校验信息，请按 [docs/BUILD-LINUX.md](docs/BUILD-LINUX.md) 自行获取合法固件后构建。

上游项目：[DDlhy/Miband-qemu-simulator](https://github.com/DDlhy/Miband-qemu-simulator)
