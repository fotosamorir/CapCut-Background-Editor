#!/usr/bin/env python3
"""Reject accidental private files in a proposed public release."""
from pathlib import Path
import re
import sys

ALLOWED = {
    '.gitignore','AGENTS.md','README.md','CONTRIBUTING.md','install.py','requirements.txt',
    'check_release.py','.github/workflows/check.yml','tests/test_distribution.py','tests/smoke_runtime.py',
    'capcut-background-editing/SKILL.md','capcut-background-editing/agents/openai.yaml',
    'capcut-background-editing/brands/_plantilla.md','capcut-background-editing/references/native-draft.md',
    'capcut-background-editing/scripts/inspect_draft.py',
    'capcut-background-editing/scripts/validate_native_draft.py',
    'capcut-background-editing/scripts/config_transaction.py',
    'capcut-background-editing/scripts/runtime.py','capcut-background-editing/scripts/transcribe.py',
}


def check(root):
    errors=[]
    for file in root.rglob('*'):
        relative=file.relative_to(root)
        if '.git' in relative.parts:
            continue
        if file.is_symlink():
            errors.append(str(relative)+': unexpected symlink');continue
        if file.is_dir():
            continue
        name=relative.as_posix()
        if name not in ALLOWED:
            errors.append(name+': file is not in the public allowlist');continue
        try:
            content=file.read_text(encoding='utf-8')
        except UnicodeError:
            errors.append(name+': unexpected binary');continue
        if re.search(r'/(?:Users|Volumes|home)/[^\s]+',content):
            errors.append(name+': machine-specific absolute path')
        if re.search(r'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',content):
            errors.append(name+': possible credential')
    for required in ALLOWED:
        if not (root/required).is_file():
            errors.append(required+': required file missing')
    return errors


if __name__=='__main__':
    failures=check(Path(__file__).resolve().parent)
    print('\n'.join(failures) if failures else 'Release allowlist and path/credential checks passed. Review the diff for client content before publishing.')
    raise SystemExit(bool(failures))
