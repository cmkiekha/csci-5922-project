"""Restore known model checkpoints from the companion release asset.

Run from any directory: python tools/restore_assets.py PATH_TO_ZIP.
Checks archive paths, sizes and SHA256 digests before writing any checkpoint.
Existing identical files are kept; different files are never overwritten.
"""
from pathlib import Path
import argparse, hashlib, json, zipfile

ROOT=Path(__file__).resolve().parents[1]

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path)
    args=parser.parse_args()
    rows=json.loads((ROOT/'assets_manifest.json').read_text())
    expected={r['path']:r for r in rows}
    with zipfile.ZipFile(args.archive) as z:
        names=z.namelist()
        if len(names)!=len(set(names)) or set(names)!=set(expected):
            raise SystemExit('Archive contents differ from the expected checkpoint manifest.')
        for name,row in expected.items():
            dest=(ROOT/name).resolve()
            if not dest.is_relative_to(ROOT) or dest==ROOT:
                raise SystemExit('Unsafe archive path.')
            info=z.getinfo(name)
            if info.file_size!=row['bytes']:
                raise SystemExit(f'Size mismatch: {name}')
            digest=hashlib.sha256(z.read(name)).hexdigest()
            if digest!=row['sha256']:
                raise SystemExit(f'Checksum mismatch: {name}')
            if dest.exists() and hashlib.sha256(dest.read_bytes()).hexdigest()!=digest:
                raise SystemExit(f'Existing file is different; move it aside first: {dest}')
        written=0
        for name in expected:
            dest=ROOT/name
            if not dest.exists():
                dest.parent.mkdir(parents=True,exist_ok=True)
                dest.write_bytes(z.read(name));written+=1
    print(f'Validated {len(expected)} checkpoints; restored {written}; existing identical files kept.')

if __name__=='__main__':main()
