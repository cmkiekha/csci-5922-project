"""Record versions and identities of the executed scientific environment."""
from pathlib import Path
import importlib.metadata, hashlib, json, platform, subprocess
root=Path(__file__).resolve().parent
packages=['numpy','scipy','pandas','scikit-learn','matplotlib','torch','torch-geometric','torch-scatter','torch-sparse']
files=['data/pilot/common.py','data/pilot/edges.npz','motif_core.py','stage2.py','next_stage.py','next_protocol.json','analyze_next.py','prepare_membership_control.py']
record=dict(stage='P18 P19 P19b P20',python=platform.python_version(),platform=platform.platform(),
    dependencies={p:importlib.metadata.version(p) for p in packages},
    sha256={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in files},
    upstream_commit=subprocess.check_output(['git','-C',str(root/'upstream'),'rev-parse','HEAD'],text=True).strip(),
    checkpoint_sha256=hashlib.sha256((root/'upstream/ckpts/motif_3g.pth').read_bytes()).hexdigest(),
    source='Real reduced PrimeKG graph carried forward from the audited P15-P17 package; no synthetic graph used.',
    executed_experimental_fits=21,separate_original_trainer_audit_replays=1,reserved_predictions=0)
(root/'results/environment.json').write_text(json.dumps(record,indent=2))
print(json.dumps(record,indent=2))
