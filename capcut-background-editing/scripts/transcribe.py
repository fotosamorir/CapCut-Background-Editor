#!/usr/bin/env python3
"""Recognize one bounded source range. The source media is never changed."""
import argparse
from dataclasses import asdict
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from runtime import load_config


def recognize(wav, output):
    import onnx_asr
    config=load_config()
    model=onnx_asr.load_model(config['model_type'],config['model_dir'],
                             quantization='int8',providers=config['providers']).with_timestamps()
    result=model.recognize(str(wav))
    with output.open('x',encoding='utf-8') as stream:
        json.dump(asdict(result),stream,ensure_ascii=False,indent=2)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source',type=Path)
    parser.add_argument('--start',type=float,default=0)
    parser.add_argument('--duration',type=float,required=True,help='Source seconds, maximum 20 per invocation')
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--worker',action='store_true',help=argparse.SUPPRESS)
    args=parser.parse_args()
    if not math.isfinite(args.start) or args.start<0 or not math.isfinite(args.duration) or not 0<args.duration<=20:
        parser.error('Use a nonnegative start and a duration between 0 and 20 seconds.')
    if not args.source.is_file():parser.error('Source file does not exist.')
    if args.output.exists():parser.error('Output already exists; choose a new path.')
    try:
        if args.worker:
            recognize(args.source,args.output)
            return 0
        config=load_config()
        with tempfile.TemporaryDirectory(prefix='capcut-asr-') as folder:
            wav=Path(folder)/'range.wav'
            subprocess.run([config['ffmpeg'],'-nostdin','-v','error','-ss',str(args.start),
                            '-i',str(args.source.resolve()),'-t',str(args.duration),'-vn','-ac','1',
                            '-ar','16000','-c:a','pcm_s16le',str(wav)],check=True,timeout=90)
            if wav.stat().st_size>20*16000*2+4096:
                raise ValueError('Extracted audio exceeds expected bounded size.')
            subprocess.run([config['python'],'-B',str(Path(__file__).resolve()),str(wav),
                            '--duration',str(args.duration),'--output',str(args.output.resolve()),'--worker'],
                           check=True,timeout=180)
        print(json.dumps({'output':str(args.output),'source_offset_seconds':args.start}))
        return 0
    except (OSError,ValueError,subprocess.SubprocessError) as exc:
        parser.exit(1,str(exc)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
