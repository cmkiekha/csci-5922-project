"""Verify every archived payload file using standard-library Python."""
from hashlib import sha256
import json
from pathlib import Path
root=Path(__file__).resolve().parent
manifest=json.loads((root/'SHA256.json').read_text())
for name,expected in manifest.items():
    p=root/name
    with p.open('rb') as f:
        digest=sha256()
        for chunk in iter(lambda:f.read(1024*1024),b''):
            digest.update(chunk)
    if digest.hexdigest()!=expected:
        raise ValueError(f'Hash mismatch: {name}')
print(f'All {len(manifest)} payloads match SHA256.json.')
