# Linux 编译、组装与运行

本文件是原 [BUILD.md](BUILD.md) 的 Linux 对应版本。目标平台为 x86-64 Linux（已在 Ubuntu 24.04 / gcc 13 实测）。QEMU 版本 11.1.50，两个型号分别编译、各自使用独立缓存。

## 1. 依赖

```bash
sudo apt update
sudo apt install -y build-essential python3 python3-pip python3-tk \
  ninja-build pkg-config libglib2.0-dev libpixman-1-dev libsdl2-dev \
  libfdt-dev zlib1g-dev libzstd-dev libbz2-dev
pip3 install littlefs-python==0.19.0
```

依赖说明：

| 依赖 | 用途 | 备注 |
| --- | --- | --- |
| gcc / g++ | 编译 QEMU | build-essential 提供 |
| python3 (3.11+) | configure / 工具脚本 / 运行时 | QEMU configure 会离线安装 vendored meson 1.12 到 `pyvenv` |
| ninja | 构建 | |
| pkg-config | 探测依赖库 | |
| glib-2.0 / pixman-1 | QEMU 必需 | |
| sdl2 | 屏幕显示窗口 | 无显示环境可用 `--headless` 运行 |
| libfdt / zlib / zstd | 设备树与压缩 | |
| littlefs-python 0.19.0 | 生成出厂区 | `pip3 install`，Linux wheel |
| python3-tk | 图形启动器/传感器面板 | 可选；缺失时自动回退命令行 |

与 Windows 原版不同，Linux 版**不需要** MSYS2、cygpath、Windows embeddable CPython、littlefs 的 Windows wheel，也**不需要**手动安装 meson（QEMU 自带 vendored wheel）。

快速检查：

```bash
./build.sh --check-only
```

## 2. 编译

```bash
./build.sh --model all -j 4
# 或单独型号
./build.sh --model band11
./build.sh --model band10pro
```

等价于直接调用底层脚本：

```bash
QEMU_BUILD_ROOT=/path/to/build/band11 BUILD_JOBS=4 \
  bash tools/build-qemu.sh band11
```

产物为 `.build/<型号>/build/qemu-system-arm`（Linux ELF）。源码在同级 `qemu/`，首次展开约 1.1 万个文件并按型号清单逐文件校验 SHA256。

### 与 Windows 构建参数的关键差异

- 输出目标由 `qemu-system-arm.exe` 改为 `qemu-system-arm`。
- 去掉 `TOOLCHAIN_ROOT` / cygpath / MSYS2 UCRT64 前缀；直接使用系统工具链。
- band10pro 额外使用 `--without-default-features --enable-tcg --enable-sdl --enable-pixman`，并禁用 vhost-user/vduse。原因：Windows 原版这些功能自动禁用，而交付的源码归档未包含 `standard-headers/linux/*`、`linux-headers/linux/*` 子模块；Linux 上若默认启用会编译失败。模拟器本身只需要 TCG + SDL + pixman。
- 修改 `source/overlays/<型号>/` 后需换新的 build root；已有缓存不会自动重做覆盖。可用 `prepare_source.py --no-verify` 展开修改后的源码再通过 `QEMU_BUILD_ROOT` 构建。

## 3. 生成全新运行目录和镜像

```bash
./tools/assemble_runtime.sh --model all --output ./dist/linux
# 只生成一个型号
./tools/assemble_runtime.sh --model band11 --output ./dist/band11-only
```

等价底层命令：

```bash
python3 -B tools/assemble_runtime.py --model all \
  --build-root ./.build --output ./dist/linux
```

工具会校验、合并仓库内固件分卷（11 NFC `4.100.139` / 10 Pro `3.101.043`），从文本配置重建出厂区并生成 Flash 镜像：

| 型号 | 新建镜像 / 状态 |
| --- | --- |
| 11 NFC | 128 KiB 出厂 LittleFS；16 MiB NOR（AP + 出厂区）；136 MiB 用户 NAND；136 MiB 资源 NAND |
| 10 Pro | 128 KiB NV LittleFS（name_max=96）；16 MiB NOR 出厂种子；首次启动创建 journal |

`build-report.json` 记录核心与固件哈希；`userdata/<型号>-image-build.json` 记录新生成镜像的哈希。生成器先在临时目录完成全部校验与生成，成功后才改名为输出目录；已有输出始终保留，重新生成请换新的 `--output`。

可选参数：

- `--factory-band11 P` / `--factory-band10pro P`：导入私人 `factory.prop`（省略则用源码中的演示配置）。
- `--firmware-band11 P` / `--firmware-band10pro P`：使用其他完整 OTA ZIP / 提取目录 / 分卷清单。
- `--intel-firmware DIR`：原始 HCI 蓝牙固件（Linux 上蓝牙直连尚需额外适配，见 README 限制说明）。

## 4. 运行

```bash
cd dist/linux
./Launch.sh                       # 命令行交互
./Launch.sh --gui                 # Tkinter 图形启动器
./Launch.sh --model band11        # 直接启动
python3 -B tools/simulator.py start --model band11 --mode offline --headless --seconds 8
python3 -B tools/simulator.py status --model band11
python3 -B tools/simulator.py stop --model band11
python3 -B tools/sensor_panel.py --model band11 --tools
```

左键点击、按住拖动滑动，熄屏后快速双击唤醒。10 Pro 可在启动器中选择显示方向（`--rotation 90/180/270`）。

无图形环境时用 `--headless`（QEMU `-display none`）运行，传感器状态仍可通过 `sensor_panel.py` 的纯文本回退查看。

## 5. 平台移植对照

| Windows 原版 | Linux 版实现 |
| --- | --- |
| `build.cmd` / `Build.ps1` | `build.sh` |
| `tools/build-qemu.sh` (MSYS2) | `tools/build-qemu.sh` (系统工具链，无 cygpath) |
| `install_core.py`（objdump 收集 DLL） | `install_core.py`（复制 ELF + ldd 记录依赖） |
| `assemble_runtime.py`（embeddable Python / wheel） | 系统 Python3 + pip littlefs；生成 `Launch.sh` |
| `Launch.cmd` / `Launcher.ps1` | `Launch.sh` / `launch.py` |
| `SensorWindow.ps1` / `*.cs` | `sensor_panel.py`（Tkinter） |
| `Initialize-NandData.ps1` | `initialize_storage._seed()` |
| `msvcrt.locking` | `fcntl.flock`（simulator / device_tools / sensor_controller / radio_guard） |

型号硬件源码 `source/overlays/<型号>/hw/` 本身已带 `#ifdef _WIN32` 的 POSIX 分支，Linux 编译无需修改。原始 Windows 脚本全部保留以便对照。
