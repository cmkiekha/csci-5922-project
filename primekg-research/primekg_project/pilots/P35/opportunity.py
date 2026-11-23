"""Describe retrieval and ordering headroom on the exact scored queries; no extra fit."""
from pathlib import Path
import numpy as np
import pandas as pd
from train import load_half, OUT

def main():
    halves=[load_half(h) for h in (0,1)]
    rows=[];available=[]
    for i,h in enumerate(halves):
        for r in h['regular']:
            hidden=int(r['den'])
            retrieved=int(np.count_nonzero(r['target']))
            top_ref=np.mean([int(r['target'][np.lexsort((r['tie'],-s.astype(float)))[:20]].sum())
                             for s in r['ref'].values()])
            rows.append(dict(path=r['path'],condition=r['condition'],coverage=retrieved/hidden,
                             achieved=top_ref/hidden,list_ceiling=min(20,retrieved)/hidden,
                             universe_ceiling=min(20,hidden)/hidden))
        for pair in h['pairs']:
            if pair['kind']!='switch': continue
            a,b=pair['views']
            n=int(np.sum(a['target']&~b['target']));m=int(np.sum(b['target']&~a['target']))
            available.append(dict(half=i,anchor=a['path'],other=b['path'],draw=pair['t'],a_distinct=n,b_distinct=m,
                                  eligible=(n>0 and m>0)))
    pd.DataFrame(available).to_csv(OUT/'switch_coverage.csv',index=False)
    q=pd.DataFrame(rows).groupby(['path','condition']).mean().groupby('condition').mean()*100
    q['ordering_headroom']=q.list_ceiling-q.achieved
    q['search_headroom']=q.universe_ceiling-q.list_ceiling
    q.to_csv(OUT/'headroom.csv')
    print(q.to_string())

if __name__=='__main__':
    main()
