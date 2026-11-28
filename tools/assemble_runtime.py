"""Assemble compiled cores, stock firmware and NEW flash into a new directory."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

from install_core import install
from firmware_bundle import extract_bundle

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ('vela_ap.bin', 'vela_resource.bin', 'vela_ota.bin', 'vela_bl2.bin')


def extract_zip(archive, destination):
    with zipfile.ZipFile(archive) as package:
        for entry in package.infolist():
            if entry.is_dir():
                continue
            path = (destination / entry.filename).resolve()
            if not path.is_relative_to(destination.resolve()):
                raise ValueError('Unsafe ZIP member')
            path.parent.mkdir(parents=True, exist_ok=True)
            with package.open(entry) as source, path.open('wb') as target:
                shutil.copyfileobj(source, target)


def firmware(source, destination, model=None):
    destination.mkdir(parents=True)
    if source.suffix.lower() == '.json' and source.is_file():
        return extract_bundle(source, destination, expected_model=model)
    elif source.is_dir():
        entries = {name: source / name for name in IMAGES if (source / name).is_file()}
        if not set(IMAGES[:3]).issubset(entries):
            raise ValueError('Firmware directory needs vela_ap.bin, vela_resource.bin, vela_ota.bin')
        for name, path in entries.items():
            shutil.copy2(path, destination / name)
    else:
        with zipfile.ZipFile(source) as package:
            for name in IMAGES:
                entries = [e for e in package.infolist() if not e.is_dir() and Path(e.filename).name == name]
                if not entries and name == 'vela_bl2.bin':
                    continue
                if len(entries) != 1:
                    raise ValueError('Missing or ambiguous firmware image: ' + name)
                with package.open(entries[0]) as src, (destination / name).open('wb') as dest:
                    shutil.copyfileobj(src, dest)
    return [{'file': p.name, 'size': p.stat().st_size,
             'sha256': hashlib.sha256(p.read_bytes()).hexdigest()} for p in destination.iterdir()]


def assemble(args):
    output = args.output.resolve()
    if output.exists():
        raise FileExistsError('Choose a new output directory; old images are preserved: ' + str(output))
    if any(output.is_relative_to(ROOT / d) for d in ('models', 'source', 'vendor', 'shared', 'tools')):
        raise ValueError('Use dist/ or a directory outside the source project')
    selected = ('band11', 'band10pro') if args.model == 'all' else (args.model,)
    for model in selected:
        if getattr(args, 'firmware_' + model) is None:
            raise ValueError('Missing --firmware-' + model)
        if not (args.build_root / model / 'build/qemu-system-arm').is_file():
            raise FileNotFoundError('Compile first: ' + model)
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=output.name + '-assembling-', dir=output.parent) as work:
        stage = Path(work) / 'runtime'
        stage.mkdir()
        for name in ('LICENSE', 'NOTICE.md'):
            shutil.copy2(ROOT / name, stage / name)
        # Linux 移植：提供命令行启动器，替代 Windows 的 Launch.cmd/Launcher.ps1。
        launcher = (
            '#!/usr/bin/env bash\n'
            'cd "$(dirname "$0")" || exit 1\n'
            'PYTHON=${PYTHON:-python3}\n'
            'exec "$PYTHON" -B tools/launch.py "$@"\n')
        launch = stage / 'Launch.sh'
        launch.write_text(launcher, encoding='utf8')
        launch.chmod(0o755)
        shutil.copytree(ROOT / 'models', stage / 'models', ignore=shutil.ignore_patterns(
            'userdata', 'artifacts', 'core', 'firmware', '__pycache__', '*.original'))
        shutil.copytree(ROOT / 'shared', stage / 'shared', ignore=shutil.ignore_patterns('__pycache__'))
        (stage / 'tools').mkdir()
        for name in ('simulator.py', 'create_images.py', 'launch.py'):
            shutil.copy2(ROOT / 'tools' / name, stage / 'tools' / name)
        # Linux 移植：使用系统 Python3；LittleFS 通过 pip 安装（import littlefs）。
        # 校验运行时依赖，避免生成后才发现缺库。
        check = subprocess.run(
            [sys.executable, '-c', 'import littlefs; import tkinter'],
            capture_output=True, text=True)
        if check.returncode:
            raise RuntimeError('缺少运行依赖（需 python3-littlefs 与 tkinter）：\n' + check.stderr)
        # 保留 factory-python 目录以兼容模块中的 sys.path 插入逻辑。
        (stage / 'shared/factory-python').mkdir(parents=True, exist_ok=True)
        (stage / 'runtime/data/share/qemu').mkdir(parents=True)
        report = {'models': {}, 'fresh_storage': True, 'old_storage_imported': False}
        if args.intel_firmware:
            target = stage / 'shared/controller-firmware/intel'
            target.mkdir(parents=True)
            for name in ('ibt-1040-4150.sfi', 'ibt-1040-4150.ddc', 'LICENCE.intel'):
                shutil.copy2(args.intel_firmware / name, target / name)
        for model in selected:
            model_root = stage / 'models' / model
            # Stale generated manifests never become input to a new image.
            (model_root / 'config/factory/manifest.json').unlink(missing_ok=True)
            prop = getattr(args, 'factory_' + model)
            if prop:
                shutil.copy2(prop, model_root / 'config/factory/factory.prop')
            images = firmware(getattr(args, 'firmware_' + model), model_root / 'firmware', model)
            core = install(model, args.build_root / model / 'build/qemu-system-arm', stage)
            subprocess.run([sys.executable, '-X', 'utf8', '-B',
                            str(stage / 'tools/create_images.py'), '--model', model], check=True)
            report['models'][model] = {'core': core, 'firmware': images}
            subprocess.run([sys.executable, '-X', 'utf8', '-B',
                            str(stage / 'tools/simulator.py'), 'check', '--model', model], check=True)
        catalog = json.loads((stage / 'models/models.json').read_text('utf8'))
        for model in set(catalog) - set(selected):
            shutil.rmtree(stage / 'models' / model)
            del catalog[model]
        (stage / 'models/models.json').write_text(json.dumps(catalog, ensure_ascii=False, indent=2), encoding='utf8')
        (stage / 'build-report.json').write_text(json.dumps(report, indent=2), encoding='utf8')
        (stage / 'README.txt').write_text(
            'Built runtime (Linux). Run "./Launch.sh" and choose a model. '
            'Flash was generated from firmware and properties; no old save was imported.\n',
            encoding='utf8')
        stage.rename(output)
    print(json.dumps({'output': str(output), 'fresh_storage': True, 'models': list(selected)}))


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--model', choices=('all', 'band11', 'band10pro'), default='all')
    p.add_argument('--build-root', type=Path, default=ROOT / '.build')
    p.add_argument('--output', type=Path, default=ROOT / 'dist/linux')
    # Linux 移植：Python 与 LittleFS 使用系统环境，以下参数保留仅为兼容旧脚本。
    p.add_argument('--toolchain', type=Path, default=Path('/usr'))
    p.add_argument('--python-embed', type=Path, help=argparse.SUPPRESS)
    p.add_argument('--python-runtime', type=Path, help=argparse.SUPPRESS)
    p.add_argument('--littlefs-wheel', type=Path, help=argparse.SUPPRESS)
    p.add_argument('--littlefs-package', type=Path, help=argparse.SUPPRESS)
    for model in ('band11', 'band10pro'):
        bundled = ROOT / 'firmware' / model / 'manifest.json'
        p.add_argument('--firmware-' + model, type=Path,
                       default=bundled if bundled.is_file() else None,
                       help='Stock OTA ZIP, extracted directory or bundle manifest; defaults to bundled firmware')
        p.add_argument('--factory-' + model, type=Path, help='Optional private factory.prop; otherwise use synthetic demo')
    p.add_argument('--intel-firmware', type=Path, help='Optional validated Intel SFI/DDC and licence directory')
    assemble(p.parse_args())
