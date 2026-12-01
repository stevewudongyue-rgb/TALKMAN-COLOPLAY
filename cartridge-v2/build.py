"""Build the V2 cartridge with the official coloX compiler; never install it."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def expand(path, parents=()):
    path = path.resolve()
    if path in parents:
        raise ValueError('Circular include')
    return re.sub(r'^#include\s+(.+?)\s*$',
                  lambda m: expand(path.parent / m[1], (*parents, path)),
                  path.read_text('utf-8'), flags=re.M)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--tool', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path, help='Use an ASCII output path on Windows')
    args = parser.parse_args()
    # The official Windows tool fails with a misleading output-open error when
    # its own installation directory contains non-ASCII characters.
    if not str(args.tool.resolve()).isascii():
        raise ValueError('Place the entire official compiler directory at an ASCII path, including its DLLs')
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = out / 'TalkManV2.clx'
    source.write_text(expand(Path(__file__).parent / 'TalkManV2.clx'), encoding='utf-8')
    rom = out / 'TalkManV2.rom'
    if rom.exists():
        raise RuntimeError('Use a new output directory; do not mistake an old ROM for this build')
    result = subprocess.run([str(args.tool.resolve()), '-d', out.as_posix()+'/', '-r', source.name,
                             '-b', rom.as_posix()], cwd=out, capture_output=True, timeout=90)
    (out / 'build.log').write_bytes(result.stdout+result.stderr)
    if result.returncode or not rom.is_file() or not 0 < rom.stat().st_size <= 525*1024:
        raise RuntimeError(f'coloX build failed: exit {result.returncode}; see {out / "build.log"}')
    report = dict(model='coloplay-v2', build=1, protocol='TM_TOUCH_2', min_spec=10,
                  screen=[480,480], rom=rom.name, bytes=rom.stat().st_size,
                  sha256=hashlib.sha256(rom.read_bytes()).hexdigest(),
                  compiler_sha256=hashlib.sha256(args.tool.read_bytes()).hexdigest(),
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  hardware_verified=False)
    (out / 'metadata.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
