"""Post-hoc diagnostic of whether trained views propose distinct recoveries on ordinary queries."""
import numpy as np
import pandas as pd
import torch
from reference import CACHE
from six_view import SixViewCorrection
from train import OUT,load_half


@torch.no_grad()
def main():
    rows=[]
    for h in [0,1]:
        test=load_half(h)
        model=SixViewCorrection('learned')
        state=torch.load(CACHE/f'six_h{1-h}_learned_last.pt',weights_only=True)
        model.load_state_dict(state['weights'])
        model.eval()
        for r in test['regular']:
            residual,w=model.views(r)
            ref=r['ref'][11]
            mixed=ref+(residual@w).numpy()
            uniform=ref+residual.mean(1).numpy()
            def top(s):
                return np.lexsort((r['tie'],-s.astype('float64')))[:20]
            sel=top(mixed)
            targets=r['target']
            current=int(targets[sel].sum())
            tops=[top(s) for s in (ref[:,None]+residual.numpy()).T]
            hits=[int(targets[t].sum()) for t in tops]
            groups={tuple(sorted(t)) for t in tops}
            rows.append(dict(path=r['path'],group=r['group'],condition=r['condition'],draw=r['draw'],den=r['den'],
                             max_weight=float(w.max()),weight_spread=float(w.max()-w.min()),
                             max_candidate_score_spread=float((residual.max(1).values-residual.min(1).values).max()),
                             unique_top20_sets=len(groups),views_have_different_hits=min(hits)!=max(hits),
                             learned_hits=current,any_view_upper_hits=max([current]+hits),
                             learned_vs_uniform_top20_sets_equal=set(sel)==set(top(uniform))))
    out=OUT/'six_view'
    q=pd.DataFrame(rows)
    q.to_csv(out/'view_inspection.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    q['individual_view_opportunity_points']=100*(q.any_view_upper_hits-q.learned_hits)/q.den
    print(q.groupby('condition')[['max_weight','weight_spread','unique_top20_sets','views_have_different_hits',
          'learned_vs_uniform_top20_sets_equal','individual_view_opportunity_points']].mean().to_string())
    print('max weight over all queries',q.max_weight.max())


if __name__=='__main__':
    main()
