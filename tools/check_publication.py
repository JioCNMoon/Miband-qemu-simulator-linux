"""Check source, bundled stock firmware and the two synthetic identity inputs."""
import argparse
import hashlib
import json
from pathlib import Path

from firmware_bundle import verify_parts

ROOT = Path(__file__).resolve().parents[1]
# mirage-linux-port 是独立的「预编译二进制 + 移植说明」交付通道：含 47MB/33MB
# 二进制与 DB/ICO 资源，按设计不纳入 bes-qemu 源码的 checksum 与发布校验体系。
# 它有自己的 README-移植说明.md 说明来源与构建方式，此处从源码 payload 排除。
EXCLUDE = {'.git', '.build', 'dist', '__pycache__', '.vs', '.idea',
           'mirage-linux-port'}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def payload():
    for p in sorted(ROOT.rglob('*')):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE for part in rel.parts):
            continue
        yield rel.as_posix(), p


def check(verify_hashes=True, verify_firmware=True):
    files = dict(payload())
    record = json.loads((ROOT / 'docs/release-manifest.json').read_text('utf8'))
    identities = record['public_identity_files']
    if {n for n in files if n.endswith('.prop')} != identities.keys():
        raise RuntimeError('Expected exactly the two public demo factory.prop files')
    for name, value in identities.items():
        if sha(ROOT / name) != value:
            raise RuntimeError('Demo identity changed; supply private properties as external build inputs: ' + name)
    firmware_files = {'firmware/README.md'}
    bundles = record['bundled_firmware']
    if bundles.keys() != record['models'].keys():
        raise RuntimeError('Expected one firmware bundle per model')
    for model, name in bundles.items():
        if name != f'firmware/{model}/manifest.json':
            raise RuntimeError('Unexpected firmware manifest path')
        if verify_firmware:
            bundle = verify_parts(ROOT / name)
            if bundle['model'] != model or bundle['version'] != record['models'][model]['firmware']:
                raise RuntimeError('Firmware model/version differs from release manifest')
            firmware_files.update(f'firmware/{model}/' + part['file'] for part in bundle['archive']['parts'])
        firmware_files.add(name)
    if verify_firmware and {n for n in files if n.startswith('firmware/')} != firmware_files:
        raise RuntimeError('Unexpected or missing files in bundled stock firmware')
    # In a clean source-only checkout the firmware .part files are not shipped
    # (see .gitignore / README "固件不分发").  With --no-firmware we still verify
    # that only the manifests + README live under firmware/, no stray files.
    for name, path in files.items():
        if name.startswith(('runtime/', 'userdata/', 'shared/factory-python/', 'shared/controller-firmware/')) or '/userdata/' in name or '/artifacts/' in name:
            raise RuntimeError('Generated or private data mixed into source: ' + name)
        if path.stat().st_size > 25_000_000:
            raise RuntimeError('Oversized source file: ' + name)
        if name.endswith(('.exe', '.dll', '.pyd', '.img', '.bin', '.sfi', '.ddc', '.original', '.journal')):
            raise RuntimeError('Runtime binary or storage mixed into source: ' + name)
    if verify_hashes:
        sums = {}
        for line in (ROOT / 'checksums.sha256').read_text('utf8').splitlines():
            value, name = line.split('  ', 1)
            sums[name] = value
        if sums.keys() != files.keys() - {'checksums.sha256'}:
            raise RuntimeError('Source file set changed; refresh checksums after review')
        for name, value in sums.items():
            if sha(files[name]) != value:
                raise RuntimeError('Hash mismatch: ' + name)
    return {'ok': True, 'kind': 'source-with-firmware', 'files': len(files),
            'bytes': sum(p.stat().st_size for p in files.values())}


if __name__ == '__main__':
    p = argparse.ArgumentParser(__doc__)
    p.add_argument('--refresh-checksums', action='store_true')
    p.add_argument('--no-firmware', action='store_true',
                   help='skip firmware .part byte verification (source-only checkout)')
    args = p.parse_args()
    if args.refresh_checksums:
        check(False, verify_firmware=False)
        (ROOT / 'checksums.sha256').write_text(''.join(f'{sha(path)}  {name}\n' for name, path in payload()
                                                     if name != 'checksums.sha256'), encoding='utf8', newline='\n')
        print(json.dumps({'ok': True, 'action': 'checksums refreshed'}, ensure_ascii=False))
    else:
        print(json.dumps(check(verify_firmware=not args.no_firmware), ensure_ascii=False))
