# Companion core（AstroBoxBridge + CEF）在 Linux 上的移植

## 结论先行

| 项 | 结果 |
|---|---|
| companion core 编译 | ✅ **成功**。`libmirage_astrobox.a`（211MB）在 Linux 完整编出，含 CEF 150.2.1 |
| 链入 Mirage | ✅ 技术上可行。`mab_init`/`mab_call` 符号成功链入，产物 123MB |
| 运行时启用 | ❌ **不可行（上游架构限制）**：GTK3/GTK4 进程级冲突，见下 |

## 为什么编译成功但默认不启用

Mirage 的 Linux GUI 用 **GTK4**（SwiftCrossUI 的 GtkBackend，官方 CI 路径）。
companion core 在 Linux 走 `frontbridge → tauri-runtime-cef → CEF 150`。
预编译的 CEF 150（cef-builds.spotifycdn.com 的 linux64 minimal 包）**依赖 GTK3**。
GTK 官方规定 GTK2/3 与 GTK4 不能在同一进程共存，实际启动即崩溃：

```
Gtk-ERROR **: GTK 2/3 symbols detected. Using GTK 2/3 and GTK 4 in the same process is not supported
```

尝试过 `--gtk-version=4`（Chromium 150 支持）：无效。因为 `libcef.so` 是 Mirage 的
DT_NEEDED，动态链接器在进程启动时就加载它及其依赖 `libgtk-3.so.0`，远早于 CEF 读取该参数。

**这正是上游 Mirage 在 Linux 有意排除 companion core 的真正根因**（不只是"缺 CEF runtime"）。
若要真正启用，二选一：
1. 用 GTK4 版 CEF（需自行编译 Chromium/CEF，把默认 GTK3 后端换成 GTK4，成本高）；
2. 把 companion 改成**独立进程**跑（自带 GTK3+CEF），与 GTK4 的 Mirage 主进程走 IPC
   （bridge 本身已是 JSON-RPC 协议，`mab_call`/callback 包一层 socket 即可，属重构）。

## 已交付的能力

- `build-companion-linux.sh`：可复现地把 companion core 在 Linux 完整编译出来。
  包含：拉取 AstroBox-NG 及 5 个嵌套模块 + 修复 `http://github.com` 依赖 + 安装 CEF
  系统库 + aria2 多线程下载 300MB CEF + `cargo build --release`。
- `Package.swift` 可选开关（在 Mirage 源码树中）：`MIRAGE_LINUX_COMPANION=1` 时把 Linux
  纳入 companion 构建。默认关闭，保持稳定版（纯 GTK4，实测可运行）。
  打开后能编出带 companion 的二进制，但运行时会因上述 GTK 冲突崩溃——开关仅用于
  后续接 GTK4 CEF / 进程隔离后再启用。

## 巨型二进制为何不随仓库分发

`libmirage_astrobox.a`（211MB）和 CEF 运行时（`libcef.so` 427MB strip 后 + 约 48MB 资源）
远超 GitHub 单文件 100MB 限制，故不入库。用 `build-companion-linux.sh` 可本地重建。
