#!/usr/bin/env python3
"""Install only native CapCut configurations; clean backups after verified success/rollback.

Plan: changes=[{target,candidate,sha256}], validate=[[argv...]], report=/absolute/path.
Never installs or copies media. Candidate validation and semantic preservation are
the caller's responsibility. Validation commands must fail on inconsistent state.
"""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile

ALLOWED = {'draft_info.json', 'draft_meta_info.json', 'project.json', 'draft_settings',
           'attachment_id_mapping.json', 'root_meta_info.json'}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def closed():
    if sys.platform != 'darwin':
        raise RuntimeError('Native installation is currently supported on macOS only')
    for name in ('CapCut', 'CapCut Helper'):
        r = subprocess.run(['pgrep', '-x', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode == 0:
            raise RuntimeError('CapCut is running; close it before installing')
        if r.returncode != 1:
            raise RuntimeError('Unable to check CapCut processes')


def atomic(path, data, mode):
    fd, name = tempfile.mkstemp(prefix='.capcut-config-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(name, mode)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def absolute(raw):
    path = Path(raw)
    if not path.is_absolute() or path.is_symlink() or path.resolve() != path:
        raise ValueError('Use absolute, normalized paths without symlinks: ' + str(path))
    return path


def apply(plan, work_root, check_closed=closed):
    changes, commands = plan.get('changes'), plan.get('validate')
    if not isinstance(changes, list) or not changes or not isinstance(commands, list) or not commands:
        raise ValueError('Nonempty changes and validation command arrays required')
    if any(not isinstance(c, list) or not c or any(not isinstance(s, str) for s in c) for c in commands):
        raise ValueError('Validation commands must be argv arrays; no shell')
    report = absolute(plan['report'])
    records, targets, sources = [], set(), set()
    for item in changes:
        target, candidate = absolute(item['target']), absolute(item['candidate'])
        if target.name not in ALLOWED or not target.is_file() or not candidate.is_file():
            raise ValueError('Existing native configurations only: ' + str(target))
        if target in targets or target == candidate or target == report or candidate == report:
            raise ValueError('Duplicate/overlapping configuration paths')
        if target.stat().st_size > 64 * 1024 * 1024 or candidate.stat().st_size > 64 * 1024 * 1024:
            raise ValueError('Configuration exceeds 64 MiB; inspect format before continuing')
        before, data = target.read_bytes(), candidate.read_bytes()
        # Reject renamed media/binary content even when a filename matches the allowlist.
        for content in (before, data):
            json.loads(content)
        actual = hashlib.sha256(before).hexdigest()
        if item['sha256'] != actual:
            raise RuntimeError('Baseline changed: ' + str(target))
        records.append({'target': str(target), 'candidate': str(candidate), 'before': actual,
                        'after': hashlib.sha256(data).hexdigest(), 'mode': target.stat().st_mode & 0o777,
                        '_before': before, '_data': data})
        targets.add(target)
        sources.add(candidate)
    if targets & sources:
        raise ValueError('Candidates must be separate from installed configurations')
    check_closed()
    folder = Path(tempfile.mkdtemp(prefix='capcut-config-backup-', dir=work_root))
    written, keep = [], False
    result = {'status': 'pending', 'files': [], 'backup_removed': False}
    try:
        for index, record in enumerate(records):
            record['backup'] = str(folder / (str(index) + '.json'))
            Path(record['backup']).write_bytes(record['_before'])
        manifest = [{k: v for k, v in r.items() if not k.startswith('_')} for r in records]
        (folder / 'manifest.json').write_text(json.dumps(manifest, indent=2))
        for record in records:
            check_closed()
            target = Path(record['target'])
            if digest(target) != record['before']:
                raise RuntimeError('Changed immediately before writing: ' + str(target))
            written.append(record)
            atomic(target, record['_data'], record['mode'])
        for command in commands:
            # Logs are bounded in time and kept out of model context. Stop runaway validators.
            subprocess.run(command, check=True, timeout=120, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        check_closed()
        if any(digest(Path(r['target'])) != r['after'] for r in records):
            raise RuntimeError('Installed configurations changed during validation')
        result.update(status='installed', files=manifest)
    except BaseException as error:
        conflicts = []
        for record in reversed(written):
            target = Path(record['target'])
            try:
                current = digest(target)
                if current == record['before']:
                    continue
                if current != record['after']:
                    raise RuntimeError('External modification; rollback would overwrite it')
                check_closed()
                atomic(target, record['_before'], record['mode'])
                if digest(target) != record['before']:
                    raise RuntimeError('Rollback hash mismatch')
            except BaseException as rollback_error:
                conflicts.append({'target': str(target), 'error': str(rollback_error)[:300]})
        keep = bool(conflicts)
        result.update(status='recovery-required' if keep else 'rolled-back',
                      error=str(error)[:500], conflicts=conflicts,
                      backup_directory=str(folder) if keep else None)
    finally:
        if not keep:
            shutil.rmtree(folder)
            result['backup_removed'] = not folder.exists()
        report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('plan', type=Path)
    a = p.parse_args()
    def interrupted(signum, frame):
        raise KeyboardInterrupt('Interrupted by signal ' + str(signum))
    signal.signal(signal.SIGTERM, interrupted)
    try:
        result = apply(json.loads(a.plan.read_text()), a.plan.resolve().parent)
        print(json.dumps({k: v for k, v in result.items() if k != 'files'}, ensure_ascii=False))
        return 0 if result['status'] == 'installed' else 1
    except (OSError, ValueError, RuntimeError, KeyError) as e:
        p.exit(1, str(e)[:500] + '\n')


if __name__ == '__main__':
    raise SystemExit(main())
