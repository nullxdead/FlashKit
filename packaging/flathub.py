"""Prepare the source entry for review, never submit a moving branch."""
from pathlib import Path
import subprocess
import yaml

def git(*args):
    return subprocess.check_output(['git',*args],text=True).strip()

tag = subprocess.check_output(['python3','release.py','tag'],text=True).strip()
commit = git('rev-parse',tag+'^{commit}')
manifest = yaml.safe_load(Path('io.github.nullxdead.FlashKit.yml').read_text())
manifest['modules'][-1]['sources']=[dict(type='git',url='https://github.com/nullxdead/FlashKit.git',tag=tag,commit=commit)]
print(yaml.safe_dump(manifest,sort_keys=False))
