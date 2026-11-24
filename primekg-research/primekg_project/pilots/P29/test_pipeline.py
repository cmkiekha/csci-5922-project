"""Temporary, artificial end-to-end smoke test of export-schema consumption.

This does NOT test the PrimeKG exporter against real caches. No mock accuracy is
published as a research result; temporary candidate scores are deleted on exit.
"""
from pathlib import Path
import gzip,hashlib,json,subprocess,sys,tempfile
import numpy as np
from evidence_graph import evidence_hash
from test_p29 import fixture
from run_p29 import fit,validate_manifest

def main():
    here=Path(__file__).resolve().parent
    ph=hashlib.sha256((here/'EXPERIMENT_PLAN.md').read_bytes()).hexdigest()
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)/'data'; out=Path(tmp)/'run'; root.mkdir(); out.mkdir()
        m=dict(policy='strict-v1',outer=0,source_commit='ARTIFICIAL_SOFTWARE_TEST',protocol_hash=ph,complete=False,files={})
        for split in ('train','hard','clean'):
            (root/split).mkdir(); m['files'][split]=[]
            for i in range(4 if split=='train' else 2):
                ids=list(range(10,34)); clues=fixture()[0]
                bundles=[dict(candidate=c,paths=fixture(c)[1],hash=evidence_hash(clues,c,fixture(c)[1])) for c in ids]
                group=i+1 if split=='train' else i+100
                q=dict(policy='strict-v1',source_commit=m['source_commit'],protocol_hash=ph,split=split,path=group,group=group,
                       fold=1 if split=='train' else 0,held=[0,1] if split=='train' else [0],draw=20,clues=clues,
                       candidate_ids=ids,tie=list(range(len(ids))),labels=[j<3 for j in range(len(ids))],hidden=4,
                       base_features=[np.random.default_rng(s+i).normal(size=(len(ids),6)).tolist() for s in (11,17,31)],
                       baseline_scores=[np.linspace(-1,1,len(ids)).tolist()]*3,bundles=bundles,
                       donors=np.roll(np.arange(len(ids)),-1).tolist(),forbidden_memberships=[])
                file=f'{split}/{i}.json.gz'
                with gzip.open(root/file,'wt') as f: json.dump(q,f)
                m['files'][split].append(dict(file=file,sha256=hashlib.sha256((root/file).read_bytes()).hexdigest(),group=group,path=group,draw=20))
        validate_manifest(m); fit(root,m,out,smoke=True)
        done=subprocess.run([sys.executable,str(here/'recheck.py'),str(out)],capture_output=True,text=True,check=True)
        checked=json.loads(done.stdout)
        result=dict(passed=checked['passed'],saved_score_rows_rechecked=checked['rows_checked'],
                    scope='Temporary artificial schema/training/serialization/metric smoke test; not PrimeKG performance.',
                    real_primekg_adapter_tested=False)
    (here/'results'/'pipeline_smoke.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result,indent=2))

if __name__=='__main__': main()
