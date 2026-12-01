#!/usr/bin/env python3
"""Runtime provisioning and diagnostics; no processing happens during import."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

REPO = 'istupakov/parakeet-tdt-0.6b-v3-onnx'
REVISION = '8f23f0c03c8761650bdb5b40aaf3e40d2c15f1ce'
MODEL_FILES = ['config.json','vocab.txt','nemo128.onnx',
               'encoder-model.int8.onnx','decoder_joint-model.int8.onnx']


def load_config():
    path = Path(os.environ.get('CAPCUT_SKILL_CONFIG',str(Path(__file__).resolve().parents[1]/'.local/config.json')))
    return json.loads(path.read_text(encoding='utf-8'))


def model_manifest(path):
    result = {}
    for name in MODEL_FILES:
        file = path/name
        digest = hashlib.sha256()
        with file.open('rb') as stream:
            for block in iter(lambda: stream.read(1024*1024),b''):
                digest.update(block)
        result[name] = {'bytes':file.stat().st_size,'sha256':digest.hexdigest()}
    model = json.loads((path/'config.json').read_text())
    if model.get('model_type') != 'nemo-conformer-tdt':
        raise ValueError('Expected a nemo-conformer-tdt model with int8 encoder and decoder.')
    return result


def provision(root, existing=None):
    import imageio_ffmpeg
    import onnx_asr
    import onnxruntime
    from PIL import Image
    model = existing or root/'models/parakeet-v3'
    if not existing:
        from huggingface_hub import snapshot_download
        print('Downloading public int8 model (~670 MB); no user media is uploaded.',flush=True)
        snapshot_download(REPO,revision=REVISION,local_dir=model,
                          allow_patterns=MODEL_FILES+['README.md','LICENSE*','NOTICE*'])
    manifest = model_manifest(model)
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ffmpeg,'-version'],check=True,stdout=subprocess.DEVNULL,timeout=15)
    config = {'python':sys.executable,'runtime_root':str(root),'ffmpeg':ffmpeg,'model_dir':str(model),
              'model_type':'nemo-conformer-tdt','quantization':'int8',
              'model_source':{'repo':REPO,'revision':REVISION} if not existing else {'kind':'user-supplied'},
              'providers':['CPUExecutionProvider']}
    (root/'model-manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    (root/'config.json').write_text(json.dumps(config,indent=2)+'\n',encoding='utf-8')


def doctor(verify=False):
    config=load_config()
    checks={key:Path(config[key]).is_file() for key in ('python','ffmpeg')}
    checks['model_files']=all((Path(config['model_dir'])/name).is_file() for name in MODEL_FILES)
    try:
        import onnx_asr,onnxruntime,imageio_ffmpeg
        from PIL import Image
        checks['packages']=True
    except ImportError:
        checks['packages']=False
    if verify:
        original=json.loads((Path(config['runtime_root'])/'model-manifest.json').read_text())
        checks['model_hashes']=model_manifest(Path(config['model_dir']))==original
    print(json.dumps({'checks':checks,'config':config},indent=2))
    return 0 if all(checks.values()) else 1


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('provision');p.add_argument('--root',type=Path,required=True);p.add_argument('--model-dir',type=Path)
    p=sub.add_parser('doctor');p.add_argument('--verify-model',action='store_true')
    args=parser.parse_args()
    try:
        if args.command=='provision':
            provision(args.root,args.model_dir);return 0
        return doctor(args.verify_model)
    except (OSError,ValueError,ImportError,subprocess.SubprocessError) as exc:
        parser.exit(1,str(exc)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
