"""Verify archive hashes and replay one query after relocating the package."""
from pathlib import Path
import hashlib,json,zipfile,subprocess,sys
import pandas as pd
R=Path(__file__).resolve().parent
archive=R/'deliverables/PrimeKG_MOTIF_P18_P20_Code_Data_Results.zip'
dest=R/'qa/relocated';dest.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    z.extractall(dest)
root=dest/'PrimeKG_MOTIF_P18_P20'
count=0
for line in (root/'SHA256SUMS.txt').read_text().splitlines():
    digest,name=line.split('  ',1)
    assert hashlib.sha256((root/name).read_bytes()).hexdigest()==digest,name
    count+=1
# Reuse the independently pinned dependency rather than download it again.
dependency=root/'upstream'
if not dependency.exists():dependency.symlink_to(R/'upstream',target_is_directory=True)
run=subprocess.run([sys.executable,str(root/'run_demo.py')],cwd=root,capture_output=True,text=True,check=True)
(R/'qa/relocated_demo.log').write_text(run.stdout+run.stderr)
a=pd.read_csv(R/'results/demo_top20.csv');b=pd.read_csv(root/'results/demo_top20.csv')
pd.testing.assert_frame_equal(a,b,check_exact=True)
result=dict(archive_payload_hashes_verified=count,relocated_query_ranking_rows=len(b),exact_rank_score_and_label_match=True,
    dependency='Pinned upstream repository reused by local symlink; no new dependency download or training.',reserved_predictions=0)
(R/'results/package_validation.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
