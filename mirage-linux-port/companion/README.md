# Companion core（AstroBoxBridge + CEF）在 Linux 上的移植

## 结论先行（2026-12-14 已修复）

| 项 | 结果 |
|---|---|
| companion core 编译 | ✅ 成功。`libmirage_astrobox.a`（211MB）在 Linux 完整编出，含 CEF 150.2.1 |
| 链入 Mirage | ✅ 成功。`mab_init`/`mab_call` 已链入 |
| **运行时启用** | ✅ **已修复，可正常运行**。GUI 实测启动无 GTK 崩溃；`mab_init` + `mab_call("status")` 实测返回正常 |
| 默认交付 | 默认二进制仍为**稳定版**（纯 GTK4，不含 companion）；companion 为可选构建开关 |

## 根因（推翻此前"不可能"的结论）

此前认为"预编译 CEF 150 依赖 GTK3，与 Mirage GUI 的 GTK4 无法同进程，故 Linux companion 不可启用"。
**该结论经实测证伪**，真正的崩溃根因是构建侧的两处错误，而非 CEF 本身：

1. `Package.swift` 里显式写了 `-lgtk-3 -lgdk-3 -lwebkit2gtk-4.1 -lsoup-3.0`。
   这使最终二进制的 `DT_NEEDED` 里直接带上 `libgtk-3.so.0`。GTK4 在 `gtk_init` 时检测到进程内
   存在 GTK2/3 符号即 `abort`：
   ```
   Gtk-ERROR **: GTK 2/3 symbols detected. Using GTK 2/3 and GTK 4 in the same process is not supported
   ```
   实测 `libcef.so` 的 `DT_NEEDED` **不含** `libgtk-3`（只有 glib/gobject/X11/pango/cairo/NSS），
   且 CEF 150 内置 GTK4 后端（`strings libcef.so | grep libgtk-4` 可见）——CEF 不是 GTK3 的来源。
2. companion 走的是 `bluetooth → frontbridge → tauri-runtime-cef`，但 `tauri`/`muda` 仍把
   `gtk`/`webkit2gtk`（Rust crate）编进静态库。这些对象带**函数级 section**且**无 `.init_array`/ctor**，
   而 `mab_*` 这条代码路径根本不创建 WebView——全是死代码。

## 修复（`Package.swift`，已同步到 `Package.swift.companion-enabled`）

- **删除** `-lgtk-3 -lgdk-3 -lwebkit2gtk-4.1 -lsoup-3.0 -latk-1.0 -latk-bridge-2.0`
  等显式 GTK3/WebKit 链接项。
- **加** `-Wl,--gc-sections`：Rust 静态库的函数级 section + 无 ctor，使未引用的 GTK3/WebView
  代码在链接期被丢弃，其 GTK3 独有符号不再进入动态符号表。
- **加** `-Wl,--unresolved-symbols=ignore-in-object-files`：死代码里的 GTK3 符号若残留为未定义，
  不做强解析（这些路径运行时从不执行）。
- **修正** Linux companion 开关的 host 条件：原来误加入 `.windows`，触发 WinUI C shim
  需要 Windows SDK 头文件而编译失败；改为仅 `[.macOS, .linux]`。
- 把整段 Linux 链接参数从 `.when(platforms:[.linux])` 改为随 companion 开关生效
  （稳定版构建不再被拖入 `-lcef`）。

修复后二进制 DT_NEEDED 只剩 `libgtk-4.so.1` + `libcef.so`（**无 GTK3/webkit**）。

## 验证记录

- `MIRAGE_LINUX_COMPANION=1 swift build --product Mirage` 构建通过。
- `xvfb-run -a Mirage`：GUI 正常渲染（"No Devices" / New Device / Browse Firmware Archives / Settings），
  进程持续运行，无 `Gtk-ERROR`。
- 独立 C harness 调 `mab_init` + `mab_call("status", NULL)`：回调正常返回 result id，无崩溃，
  证明 companion core 运行时可用（非仅链接成功）。
- 稳定版（无开关）构建：DT_NEEDED 无 libcef、无 mab 符号，保持可运行。

## 如何构建 companion 版

```bash
# 1. 先编译 companion core 静态库 + CEF runtime（见 build-companion-linux.sh）
./companion/build-companion-linux.sh /path/to/Mirage

# 2. 用修复后的 Package.swift 覆盖源码树
cp companion/Package.swift.companion-enabled /path/to/Mirage/Package.swift

# 3. 构建 companion 版 Mirage
cd /path/to/Mirage
MIRAGE_LINUX_COMPANION=1 swift build --product Mirage

# 4. 运行时需要 libcef 路径（libcef.so 与 .pak/icudtl.dat 在 AstroBoxBridge/target/release）
export LD_LIBRARY_PATH=/path/to/Mirage/AstroBoxBridge/target/release:$LD_LIBRARY_PATH
```

## 巨型二进制为何不随仓库分发

`libmirage_astrobox.a`（211MB）和 CEF runtime（`libcef.so` strip 后约 249MB + 约 48MB 资源）
远超 GitHub 单文件 100MB 限制，故不入库。用 `build-companion-linux.sh` 可本地重建。
默认交付的稳定版 Mirage 不含 companion，双击即用、无需 CEF。
