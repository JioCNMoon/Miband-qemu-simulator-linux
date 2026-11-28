"""安装新编译的 QEMU ELF 到运行目录（Linux 版）。

Windows 原版会用 objdump 收集 DLL 闭包；Linux 上核心是动态链接 ELF，
系统动态链接器会自动解析依赖，因此只需复制可执行文件并记录 ldd 依赖。
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess


def install(model, executable, output):
    executable = Path(executable).resolve()
    output = Path(output).resolve()
    if not executable.is_file():
        raise FileNotFoundError(executable)

    target = output / 'models' / model / 'core/qemu-system-arm'
    if target.exists():
        raise FileExistsError('选择新的运行目录；已有核心不会被覆盖: ' + str(target))

    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(executable, target)
    target.chmod(0o755)

    # 记录动态依赖，便于排查运行目录缺库问题
    dependencies = []
    try:
        result = subprocess.run(['ldd', str(target)], capture_output=True, text=True, check=True)
        for line in result.stdout.splitlines():
            parts = line.strip().split()
            if len(parts) >= 3 and parts[1] == '=>' and parts[2] != 'not':
                dependencies.append(Path(parts[2]).name)
    except (OSError, subprocess.CalledProcessError):
        pass

    return {'model': model,
            'sha256': hashlib.sha256(target.read_bytes()).hexdigest(),
            'format': 'elf',
            'shared_libraries': dependencies}


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--model', choices=('band11', 'band10pro'), required=True)
    p.add_argument('--executable', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(install(a.model, a.executable, a.output)))
