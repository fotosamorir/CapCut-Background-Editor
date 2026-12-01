"""Opt-in integration smoke check for an isolated installation, never real media."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import wave


def main():
    skill=Path(sys.argv[1]).resolve()
    work=Path(sys.argv[2]).resolve()
    config_path=skill/'.local/config.json'
    config=json.loads(config_path.read_text())
    env=dict(os.environ,CAPCUT_SKILL_CONFIG=str(config_path),PYTHONNOUSERSITE='1',PYTHONDONTWRITEBYTECODE='1')
    env.pop('PYTHONPATH',None)
    python=config['python']
    subprocess.run([python,'-B',str(skill/'scripts/runtime.py'),'doctor','--verify-model'],env=env,check=True,timeout=180)
    with tempfile.TemporaryDirectory(prefix='capcut-smoke-',dir=work) as temporary:
        folder=Path(temporary);source=folder/'synthetic-silence.wav';output=folder/'tokens.json'
        with wave.open(str(source),'wb') as audio:
            audio.setnchannels(1);audio.setsampwidth(2);audio.setframerate(16000)
            audio.writeframes(b'\0'*32000)
        subprocess.run([python,'-B',str(skill/'scripts/transcribe.py'),str(source),
                        '--duration','1','--output',str(output)],env=env,check=True,timeout=300)
        result=json.loads(output.read_text())
        if not isinstance(result,dict) or not isinstance(result.get('text'),str):
            raise ValueError('ASR result does not contain a text field.')
    print('Isolated installation, model loading and synthetic ASR passed; speech accuracy and native CapCut render are not assessed.')


if __name__=='__main__':
    main()
