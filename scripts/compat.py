from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((ROOT / 'manifest.json').read_text(encoding='utf-8'))
PATCH = ROOT / MANIFEST['patch']


def fail(message: str, code: int = 1) -> int:
    print(f'error: {message}', file=sys.stderr)
    return code


def git(target: Path, args: list[str], *, check: bool = True) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(['git', '-C', str(target), *args], text=True, encoding='utf-8',
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if check and result.returncode:
        sys.stdout.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise subprocess.CalledProcessError(result.returncode, result.args)
    return result


def validate(target: Path) -> None:
    if not PATCH.is_file() or hashlib.sha256(PATCH.read_bytes()).hexdigest() != MANIFEST['patchSha256']:
        raise ValueError('patch hash does not match manifest.json')
    top = git(target, ['rev-parse', '--show-toplevel']).stdout.strip()
    if not top:
        raise ValueError('target is not a Git worktree')
    pubspec = target / 'app/pubspec.yaml'
    if not pubspec.is_file() or 'name: dsh_app' not in pubspec.read_text(encoding='utf-8'):
        raise ValueError('target is not a DSH Go source tree')


def can_apply(target: Path, reverse: bool = False) -> bool:
    args = ['apply', '--check']
    if reverse:
        args.append('-R')
    args.append(str(PATCH))
    return git(target, args, check=False).returncode == 0


def main() -> int:
    parser = argparse.ArgumentParser(description='Apply, inspect or remove the DSH Go realtime compatibility layer.')
    parser.add_argument('command', choices=['apply', 'status', 'remove'])
    parser.add_argument('--target', type=Path, required=True, help='DSH Go Git worktree')
    args = parser.parse_args()
    target = args.target.resolve()
    try:
        validate(target)
        if args.command == 'status':
            if can_apply(target, reverse=True):
                print('applied: realtime compatibility patch is present')
                return 0
            if can_apply(target):
                print('not-applied: official tree accepts the compatibility patch')
                return 3
            print('manual-review: upstream or local changes require a three-way merge')
            return 2
        if args.command == 'apply':
            if can_apply(target, reverse=True):
                print('already applied; nothing changed')
                return 0
            result = git(target, ['apply', '--3way', '--whitespace=nowarn', str(PATCH)], check=False)
            if result.returncode:
                sys.stdout.write(result.stdout)
                sys.stderr.write(result.stderr)
                return fail('patch needs manual conflict resolution; official source was not silently overwritten')
            print('applied: realtime compatibility layer is present')
            return 0
        result = git(target, ['apply', '-R', '--3way', '--whitespace=nowarn', str(PATCH)], check=False)
        if result.returncode:
            sys.stdout.write(result.stdout)
            sys.stderr.write(result.stderr)
            return fail('cannot remove cleanly; resolve upstream/local changes before retrying')
        print('removed: official source behavior is restored')
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        return fail(str(error))


if __name__ == '__main__':
    raise SystemExit(main())
