"""Install the five skills into an existing workspace without overwriting files."""
import argparse, shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def install(workspace):
    workspace=Path(workspace).resolve(strict=True)
    if not workspace.is_dir(): raise ValueError('Workspace must be a directory')
    source=ROOT/'.agents'/'skills'; target=workspace/'.agents'/'skills'
    for p in (workspace/'.agents',target):
        if p.is_symlink(): raise ValueError(f'Refusing symlink: {p}')
    skills=sorted(p for p in source.iterdir() if (p/'SKILL.md').is_file())
    collisions=[p.name for p in skills if (target/p.name).exists() or (target/p.name).is_symlink()]
    if collisions: raise FileExistsError('Existing skills: '+', '.join(collisions)+'; nothing copied')
    target.mkdir(parents=True,exist_ok=True)
    for skill in skills: shutil.copytree(skill,target/skill.name)
    return [p.name for p in skills]

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('workspace'); a=p.parse_args()
    try: print('Installed: '+', '.join(install(a.workspace)))
    except (ValueError,OSError) as e: p.exit(1,f'Error: {e}\n')
if __name__=='__main__': main()
