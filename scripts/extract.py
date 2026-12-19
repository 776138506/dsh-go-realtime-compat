from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST_PATH = ROOT / 'manifest.json'
MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding='utf-8'))
PATHS = MANIFEST['files']


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(args: list[str], cwd: Path, *, capture: bool = False) -> str:
    result = subprocess.run(args, cwd=cwd, check=True, text=True, encoding='utf-8',
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout if capture else ''


def copy_selected(source: Path, target: Path) -> None:
    for rel in PATHS:
        src = source / rel
        dst = target / rel
        if src.is_file():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)


def initialize(repo: Path, source: Path, label: str) -> None:
    repo.mkdir()
    copy_selected(source, repo)
    run(['git', 'init', '-q'], repo)
    run(['git', 'config', 'core.autocrlf', 'false'], repo)
    run(['git', 'add', '-A'], repo)
    run(['git', '-c', f'user.name={label}', '-c', 'user.email=compat@localhost',
         'commit', '-q', '-m', 'Official baseline'], repo)


def main() -> None:
    parser = argparse.ArgumentParser(description='Regenerate realtime.patch from two DSH Go source trees.')
    parser.add_argument('--base', type=Path, required=True, help='Unmodified official source snapshot')
    parser.add_argument('--modified', type=Path, required=True, help='Source containing the compatibility layer')
    args = parser.parse_args()
    base = args.base.resolve()
    modified = args.modified.resolve()
    for rel in PATHS:
        src = modified / rel
        if src.is_file() and b'\r\n' in src.read_bytes():
            raise SystemExit(f'normalize LF before extraction: {rel}')
    baseline = hashlib.sha256()
    for rel in PATHS:
        baseline.update(rel.encode() + b'\0')
        src = base / rel
        baseline.update((digest(src) if src.is_file() else 'absent').encode() + b'\0')
    MANIFEST['upstream']['baselineSha256'] = baseline.hexdigest()

    with tempfile.TemporaryDirectory(prefix='realtime-compat-extract-') as temporary:
        work = Path(temporary)
        repo = work / 'repo'
        initialize(repo, base, 'Compat Extractor')
        copy_selected(modified, repo)
        for rel in PATHS:
            if not (modified / rel).is_file() and (repo / rel).exists():
                (repo / rel).unlink()
        run(['git', 'add', '-A'], repo)
        patch = run(['git', 'diff', '--cached', '--binary', '--full-index', 'HEAD'], repo, capture=True)
        patch_path = ROOT / MANIFEST['patch']
        patch_path.parent.mkdir(parents=True, exist_ok=True)
        patch_path.write_text(patch, encoding='utf-8', newline='\n')
        MANIFEST['patchSha256'] = digest(patch_path)

        verify = work / 'verify'
        initialize(verify, base, 'Compat Verifier')
        run(['git', 'apply', '--check', str(patch_path)], verify)
        run(['git', 'apply', str(patch_path)], verify)
        for rel in PATHS:
            expected = modified / rel
            actual = verify / rel
            assert expected.is_file() == actual.is_file(), rel
            if expected.is_file():
                assert digest(expected) == digest(actual), rel
        run(['git', 'apply', '-R', '--check', str(patch_path)], verify)
        run(['git', 'apply', '-R', str(patch_path)], verify)
        for rel in PATHS:
            expected = base / rel
            actual = verify / rel
            assert expected.is_file() == actual.is_file(), rel
            if expected.is_file():
                assert digest(expected) == digest(actual), rel

    MANIFEST_PATH.write_text(json.dumps(MANIFEST, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'verified {len(PATHS)} files; patch sha256={MANIFEST["patchSha256"]}')


if __name__ == '__main__':
    main()
