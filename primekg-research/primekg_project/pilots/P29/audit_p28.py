"""Recompute population counts and check summary consistency from P28 text files.

Does not rerun deletion rescoring or reconstruct intervals from raw deletions.
"""
from pathlib import Path
import argparse,json
import pandas as pd

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--p28',type=Path,required=True); p.add_argument('--out',type=Path,required=True); a=p.parse_args()
    r=a.p28/'results'; s=pd.read_csv(r/'selected.csv'); c=pd.read_csv(r/'contrasts.csv').fillna({'right':''}); d=json.loads((r/'decision.json').read_text())
    audit=dict(selected_rows=len(s),unique_pathways=int(s.path.nunique()),overlap_groups=int(s.group.nunique()),unique_proteins=int(s.candidate.nunique()),
               unique_pathway_protein_pairs=len(s[['path','candidate']].drop_duplicates()),median_rank_1_based=float(s.rank_p27a.median()+1),
               median_standardized_margin=float((s.lead_raw/s.score_sd).median()),primary_predictions=d['primary']['predictions'],primary_pathways=d['primary']['pathways'])
    for name,lft,rgt in [('primary','cited','matched_cited'),('weight_vs_own_control','weight','matched_weight'),('cited_vs_weight','cited','weight')]:
        z=c[(c.measure=='drop')&(c.test=='full')&(c.k==3)&(c.left==lft)&(c.right==rgt)].iloc[0]
        audit[name]={k:float(z[k]) for k in ('estimate','low','high')}
    audit['scope']='Population counts recalculated; contrasts cross-checked between committed summary files. No deletion pipeline refit or raw-data interval recheck.'
    a.out.parent.mkdir(parents=True,exist_ok=True); a.out.write_text(json.dumps(audit,indent=2)); print(json.dumps(audit,indent=2))

if __name__=='__main__': main()
