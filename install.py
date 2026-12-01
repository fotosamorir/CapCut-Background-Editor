#!/usr/bin/env python3
"""Install a separate skill copy and its private runtime. Never edit a project."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import venv

ROOT = Path(__file__).resolve().parent
VERSION = '0.1.0'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true', help='Print locations without writes or downloads')
    parser.add_argument('--skill-home', type=Path, help='Directory containing installed skills')
    parser.add_argument('--runtime-root', type=Path, help='New, empty runtime directory')
    parser.add_argument('--model-dir', type=Path, help='Reuse an existing ONNX TDT int8 model instead of downloading')
    args = parser.parse_args()
    codex_home = Path(os.environ.get('CODEX_HOME', str(Path.home()/'.codex')))
    home = (args.skill_home or codex_home/'skills').expanduser().resolve()
    destination = home/'capcut-background-editing'
    runtime = (args.runtime_root or Path.home()/'Library/Application Support/capcut-background-editing'/VERSION).expanduser().resolve()
    model = args.model_dir.expanduser().resolve() if args.model_dir else None
    if args.dry_run:
        print(json.dumps({'skill':str(destination),'runtime':str(runtime),'model':str(model) if model else 'download pinned public model','overwrite':False}, indent=2))
        return 0
    if sys.platform != 'darwin':
        parser.error('This native CapCut workflow currently supports macOS only.')
    if not (3,12) <= sys.version_info[:2] < (3,13):
        parser.error('Use Python 3.12. Install it from python.org before running this installer.')
    if destination.exists() or destination.is_symlink():
        parser.error('An installed skill already exists. It has not been changed. Use --skill-home for an isolated install.')
    if runtime.exists() or runtime.is_symlink():
        parser.error('The runtime location already exists. Reuse its installed skill or choose a new --runtime-root.')
    if runtime == home or runtime in home.parents or home in runtime.parents:
        parser.error('Keep runtime and skill directories separate.')
    if model and not model.is_dir():
        parser.error('--model-dir must be an existing directory.')
    anchor = runtime.parent
    while not anchor.exists():
        anchor = anchor.parent
    if shutil.disk_usage(anchor).free < 3*1024**3:
        parser.error('At least 3 GiB free space is required for installation.')
    runtime.mkdir(parents=True)
    print('Creating isolated environment; downloading packages from PyPI.', flush=True)
    try:
        venv.EnvBuilder(with_pip=True).create(runtime/'venv')
        python = runtime/'venv/bin/python'
        env = dict(os.environ, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1')
        env.pop('PYTHONPATH', None)
        subprocess.run([str(python),'-m','pip','install','--disable-pip-version-check','--no-cache-dir',
                        '--only-binary=:all:','-r',str(ROOT/'requirements.txt')], check=True, timeout=1200, env=env)
        command = [str(python),'-B',str(ROOT/'capcut-background-editing/scripts/runtime.py'),
                   'provision','--root',str(runtime)]
        if model:
            command += ['--model-dir',str(model)]
        subprocess.run(command, check=True, timeout=1800, env=env)
        frozen = subprocess.run([str(python),'-m','pip','freeze'],check=True, capture_output=True, text=True, env=env)
        (runtime/'installed-packages.txt').write_text(frozen.stdout, encoding='utf-8')
        home.mkdir(parents=True, exist_ok=True)
        stage = Path(tempfile.mkdtemp(prefix='.capcut-skill-',dir=home))
        try:
            shutil.copytree(ROOT/'capcut-background-editing',stage/'skill',
                            ignore=shutil.ignore_patterns('__pycache__','.local','*.pyc'))
            config = stage/'skill/.local/config.json'
            config.parent.mkdir()
            config.write_bytes((runtime/'config.json').read_bytes())
            # Recheck just before publication. Never replace an existing installation.
            if destination.exists() or destination.is_symlink():
                raise FileExistsError('Installation appeared while provisioning; it was not changed.')
            (stage/'skill').rename(destination)
        finally:
            shutil.rmtree(stage)
        print('Installed: '+str(destination))
        print('Runtime: '+str(runtime))
        print('Restart Codex, then use $capcut-background-editing.')
        return 0
    except (OSError,subprocess.SubprocessError) as exc:
        print('Installation incomplete: '+str(exc),file=sys.stderr)
        print('Partial downloads were kept for diagnosis at '+str(runtime),file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
