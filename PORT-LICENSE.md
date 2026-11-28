# Linux 移植层授权声明

本项目是 [DDlhy/Miband-qemu-simulator](https://github.com/DDlhy/Miband-qemu-simulator) 的 **Linux 原生移植**。本声明只针对本次移植新编写或实质性改造的部分，不改变任何上游组件的许可证。

## 移植层：GPL-3.0-or-later

以下由本次移植新编写或实质性改造的文件，采用 **GNU General Public License v3.0 or later** 授权。完整许可证文本见 [`LICENSES/band11/GPL-3.0-or-later.txt`](LICENSES/band11/GPL-3.0-or-later.txt)。

- `build.sh` — Linux 编译入口
- `tools/build-qemu.sh` — Linux 原生工具链编译脚本
- `tools/install_core.py` — ELF 核心安装与动态依赖记录
- `tools/assemble_runtime.py` / `tools/assemble_runtime.sh` — 运行目录与镜像组装
- `tools/launch.py` / `tools/sensor_panel.py` — Tkinter 启动器与传感器面板
- `tools/simulator.py` — 进程监督（Windows 锁/弹窗改为 POSIX 实现）
- `shared/python/radio_guard.py` — 无线互斥锁的 POSIX 实现
- `models/band11/tools/run_offline.py`、`microphone_backend.py`、`device_tools.py`、`qmp_client.py`
- `models/band10pro/tools/run_p67.py`、`device_tools.py`、`sensor_controller.py`、`qmp_client.py`
- `README.md`、`docs/BUILD-LINUX.md`

你可以自由地使用、修改和再分发这些文件，条件是遵守 GPLv3-or-later 的条款（包括开源修改后的源码、保留版权与许可声明、不提供额外限制）。

## 上游与第三方组件：保留原许可

| 组件 | 许可证 | 依据 |
| --- | --- | --- |
| QEMU 11.1.50 及型号硬件模型 | GPLv2（含 per-file 例外） | 根 [`LICENSE`](LICENSE)、`LICENSES/*/QEMU-COPYING.txt`、`NOTICE.md` |
| BES 参考模型 | 上游原许可 | `NOTICE.md`、`source/overlays/` |
| CPython / SDL2 / GLib / pixman / libfdt / LittleFS 等 | 各自许可证 | `LICENSES/`、各源码归档 |
| 原厂固件（AP / 资源 / OTA / BL2） | **权利归原厂所有，不随本仓库分发** | `NOTICE.md`、`firmware/README.md` |

本声明**不构成**对上游未确认贡献的新授权，也**不授予**任何固件、字体、表盘或应用包的再分发权。`LICENSES/` 中的文本为参考副本，不改变原有归属。分发包含上游组件或生成产物的二进制时，仍需履行其各自的源码提供与声明保留义务。

## 固件获取

`firmware/` 目录仅保留清单与校验信息（`manifest.json`、`README.md`），固件二进制分卷未包含在本公开仓库中。请按 [`docs/BUILD-LINUX.md`](docs/BUILD-LINUX.md) 中的说明，从合法渠道自行获取并使用清单中的 SHA256 校验后再构建。
