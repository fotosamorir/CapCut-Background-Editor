import copy
from dataclasses import dataclass
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch,MagicMock

ROOT=Path(__file__).resolve().parents[1]
SCRIPTS=ROOT/'capcut-background-editing/scripts'
sys.path.insert(0,str(SCRIPTS))


def module(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    result=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


transaction=module('transaction',SCRIPTS/'config_transaction.py')
validator=module('validator',SCRIPTS/'validate_native_draft.py')
inspect=module('inspect',SCRIPTS/'inspect_draft.py')
installer=module('installer',ROOT/'install.py')
runtime=module('runtime_test',SCRIPTS/'runtime.py')
transcribe=module('transcribe_test',SCRIPTS/'transcribe.py')
release=module('release',ROOT/'check_release.py')


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(prefix='capcut-synthetic-')
        self.addCleanup(self.folder.cleanup)
        self.base=Path(self.folder.name).resolve()

    def plan(self,command):
        target=self.base/'draft_info.json';candidate=self.base/'candidate.json'
        target.write_text('{"value":1}');candidate.write_text('{"value":2}')
        return {'changes':[{'target':str(target),'candidate':str(candidate),'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}],
                'validate':[command],'report':str(self.base/'report.json')}

    def test_transaction_success(self):
        p=self.plan([sys.executable,'-c','import sys;sys.exit(0)'])
        result=transaction.apply(p,self.base,check_closed=lambda:None)
        self.assertEqual(result['status'],'installed')
        self.assertEqual(json.loads((self.base/'draft_info.json').read_text()),{'value':2})
        self.assertFalse(list(self.base.glob('capcut-config-backup-*')))

    def test_transaction_failed_validation_rolls_back(self):
        p=self.plan([sys.executable,'-c','import sys;sys.exit(1)'])
        result=transaction.apply(p,self.base,check_closed=lambda:None)
        self.assertEqual(result['status'],'rolled-back')
        self.assertEqual(json.loads((self.base/'draft_info.json').read_text()),{'value':1})

    def test_changed_baseline_prevents_writes(self):
        p=self.plan([sys.executable,'-c','pass'])
        target=self.base/'draft_info.json';target.write_text('{"value":3}')
        with self.assertRaises(RuntimeError):transaction.apply(p,self.base,check_closed=lambda:None)
        self.assertEqual(json.loads(target.read_text()),{'value':3})
        self.assertFalse(list(self.base.glob('capcut-config-backup-*')))

    def test_ini_is_rejected_before_writing(self):
        p=self.plan([sys.executable,'-c','pass'])
        target=self.base/'draft_settings';target.write_text('[general]\nvalue=1\n')
        p['changes'][0]['target']=str(target)
        p['changes'][0]['sha256']=hashlib.sha256(target.read_bytes()).hexdigest()
        with self.assertRaises(ValueError):transaction.apply(p,self.base,check_closed=lambda:None)
        self.assertEqual(target.read_text(),'[general]\nvalue=1\n')

    def test_external_change_is_not_overwritten_during_rollback(self):
        target=self.base/'draft_info.json'
        code='from pathlib import Path;Path('+repr(str(target))+').write_text(\'{"value":9}\');raise SystemExit(1)'
        p=self.plan([sys.executable,'-c',code])
        result=transaction.apply(p,self.base,check_closed=lambda:None)
        self.assertEqual(result['status'],'recovery-required')
        self.assertEqual(json.loads(target.read_text()),{'value':9})
        self.assertTrue(Path(result['backup_directory']).is_dir())

    def test_validator_catches_out_of_range_source(self):
        d={'duration':1000000,'fps':30,'materials':{'videos':[{'id':'m','type':'video','duration':1000000}]},
           'tracks':[{'id':'t','type':'video','segments':[{'id':'s','material_id':'m','target_timerange':{'start':0,'duration':1000000},'source_timerange':{'start':0,'duration':1000000}}]}]}
        baseline=copy.deepcopy(d)
        self.assertEqual(validator.validate(d,self.base/'draft.json')['status'],'PASS')
        self.assertEqual(d,baseline)
        d['tracks'][0]['segments'][0]['source_timerange']['start']=500000
        self.assertEqual(validator.validate(d,self.base/'draft.json')['status'],'FAIL')

    def test_inspection_selects_only_requested_fields(self):
        d={'id':'synthetic','private':'not_requested','materials':{},'tracks':[]}
        self.assertEqual(inspect.inspect(d,fields=['id']),{'id':'synthetic'})

    def test_installer_dry_run_writes_nothing(self):
        process=subprocess.run([sys.executable,'-B',str(ROOT/'install.py'),'--dry-run',
                                '--skill-home',str(self.base/'skills'),'--runtime-root',str(self.base/'runtime')],
                               capture_output=True,text=True,check=True)
        self.assertFalse(json.loads(process.stdout)['overwrite'])
        self.assertEqual(list(self.base.iterdir()),[])

    def test_installer_preserves_existing_skill(self):
        home=self.base/'skills';existing=home/'capcut-background-editing';existing.mkdir(parents=True)
        marker=existing/'keep.txt';marker.write_text('existing')
        with patch.object(sys,'argv',['install.py','--skill-home',str(home),'--runtime-root',str(self.base/'runtime')]), \
             patch.object(sys,'platform','darwin'),patch.object(sys,'version_info',(3,12,0)), \
             patch('sys.stderr',new_callable=io.StringIO),patch.object(installer.venv,'EnvBuilder') as create:
            with self.assertRaises(SystemExit):installer.main()
            create.assert_not_called()
        self.assertEqual(marker.read_text(),'existing')
        self.assertFalse((self.base/'runtime').exists())

    def test_install_publishes_copy_only_after_runtime_is_ready(self):
        home=self.base/'skills';data=self.base/'runtime'
        def run(command,**kwargs):
            if 'provision' in command:
                (data/'config.json').write_text(json.dumps({'python':str(data/'venv/bin/python')}))
            return subprocess.CompletedProcess(command,0,stdout='synthetic-package==1.0\n')
        with patch.object(sys,'argv',['install.py','--skill-home',str(home),'--runtime-root',str(data)]), \
             patch.object(sys,'platform','darwin'),patch.object(sys,'version_info',(3,12,0)), \
             patch.object(installer.venv,'EnvBuilder'),patch.object(installer.subprocess,'run',side_effect=run), \
             patch('sys.stdout',new_callable=io.StringIO):
            self.assertEqual(installer.main(),0)
        installed=home/'capcut-background-editing'
        self.assertTrue((installed/'SKILL.md').is_file())
        self.assertTrue((installed/'brands/_plantilla.md').is_file())
        self.assertEqual((installed/'.local/config.json').read_bytes(),(data/'config.json').read_bytes())

    def test_failed_provision_does_not_publish_skill(self):
        home=self.base/'skills';data=self.base/'runtime'
        with patch.object(sys,'argv',['install.py','--skill-home',str(home),'--runtime-root',str(data)]), \
             patch.object(sys,'platform','darwin'),patch.object(sys,'version_info',(3,12,0)), \
             patch.object(installer.venv,'EnvBuilder'), \
             patch.object(installer.subprocess,'run',side_effect=subprocess.CalledProcessError(1,['synthetic'])), \
             patch('sys.stdout',new_callable=io.StringIO),patch('sys.stderr',new_callable=io.StringIO):
            self.assertEqual(installer.main(),1)
        self.assertFalse((home/'capcut-background-editing').exists())

    def test_model_hash_manifest_detects_changed_resource(self):
        for filename in runtime.MODEL_FILES:
            (self.base/filename).write_text('{"model_type":"nemo-conformer-tdt"}' if filename=='config.json' else 'synthetic')
        first=runtime.model_manifest(self.base)
        (self.base/'vocab.txt').write_text('modified')
        self.assertNotEqual(runtime.model_manifest(self.base),first)

    def test_runtime_pins_download_and_records_own_paths(self):
        def download(repo,revision,local_dir,allow_patterns):
            self.assertEqual(repo,runtime.REPO)
            self.assertEqual(revision,runtime.REVISION)
            local_dir.mkdir(parents=True)
            for name in runtime.MODEL_FILES:
                (local_dir/name).write_text('{"model_type":"nemo-conformer-tdt"}' if name=='config.json' else 'synthetic')
        hub=MagicMock();hub.snapshot_download.side_effect=download
        ffmpeg=MagicMock();ffmpeg.get_ffmpeg_exe.return_value=str(self.base/'ffmpeg')
        stubs={'huggingface_hub':hub,'imageio_ffmpeg':ffmpeg,'onnx_asr':MagicMock(),'onnxruntime':MagicMock(),'PIL':MagicMock()}
        with patch.dict(sys.modules,stubs),patch.object(runtime.subprocess,'run'),patch('sys.stdout',new_callable=io.StringIO):
            runtime.provision(self.base)
        config=json.loads((self.base/'config.json').read_text())
        self.assertEqual(config['runtime_root'],str(self.base))
        self.assertEqual(config['model_source']['revision'],runtime.REVISION)
        self.assertTrue((self.base/'model-manifest.json').is_file())

    def test_transcribe_rejects_unbounded_range_before_processing(self):
        with patch.object(sys,'argv',['transcribe.py','missing.mov','--duration','999','--output',str(self.base/'out.json')]), \
             patch('sys.stderr',new_callable=io.StringIO),patch.object(transcribe.subprocess,'run') as run:
            with self.assertRaises(SystemExit):transcribe.main()
            run.assert_not_called()

    def test_transcribe_serializes_original_tokens_without_overwrite(self):
        @dataclass
        class Result:
            text:str='Synthetic sample'
            tokens:tuple=('Synthetic',' sample')
            timestamps:tuple=(0.0,0.5)
        mock_asr=MagicMock();mock_asr.load_model.return_value.with_timestamps.return_value.recognize.return_value=Result()
        config={'model_type':'nemo-conformer-tdt','model_dir':str(self.base),'providers':['CPUExecutionProvider']}
        output=self.base/'tokens.json'
        with patch.dict(sys.modules,{'onnx_asr':mock_asr}),patch.object(transcribe,'load_config',return_value=config):
            transcribe.recognize(self.base/'synthetic.wav',output)
            self.assertEqual(json.loads(output.read_text())['tokens'],['Synthetic',' sample'])
            with self.assertRaises(FileExistsError):transcribe.recognize(self.base/'synthetic.wav',output)

    def test_release_check_rejects_completed_brand_file(self):
        brand=self.base/'capcut-background-editing/brands/client.md';brand.parent.mkdir(parents=True);brand.write_text('client data')
        errors=release.check(self.base)
        self.assertTrue(any('client.md: file is not in' in line for line in errors))


if __name__=='__main__':
    unittest.main()
