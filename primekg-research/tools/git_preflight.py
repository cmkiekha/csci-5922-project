"""Inspect files that Git would track; never stage, commit or push anything.

Run after copying primekg-research into the existing cloned repository.
Checks the WHOLE Git working tree, including tracked files outside this folder.
Untracked files excluded by .gitignore are skipped; files already tracked are
checked even when a later ignore rule matches them. Not a full secret scanner.
"""
from pathlib import Path
import json, subprocess, sys

def main():
    try:
        root=Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],text=True).strip())
        raw=subprocess.check_output(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=root)
    except (subprocess.CalledProcessError,FileNotFoundError):
        raise SystemExit('Run inside your existing cloned Git repository. This script does not initialize Git.')
    entries=[];blocked=[];sensitive=[];warn=[]
    for name in sorted(set(raw.decode().split('\0'))- {''}):
        p=root/name
        if not p.is_file():continue
        size=p.stat().st_size;entries.append((name,size))
        if size>100*1024**2:blocked.append(name)
        elif size>50*1024**2:warn.append(name)
        if p.name=='.env' or p.suffix in ('.pem','.key') or p.name in ('id_rsa','id_ed25519'):sensitive.append(name)
    result=dict(files=len(entries),bytes=sum(s for _,s in entries),
        over_100_MiB=blocked,over_50_MiB=warn,credential_filenames=sensitive,
        largest_files=sorted(entries,key=lambda x:-x[1])[:8],
        scope='Current tracked plus non-ignored untracked files; does not inspect past commits or all credential patterns.')
    print(json.dumps(result,indent=2))
    return 1 if blocked or sensitive else 0

if __name__=='__main__':sys.exit(main())
