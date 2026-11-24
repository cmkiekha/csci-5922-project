"""Describe nuisance balance, residual overlap, and which genuine targets escaped retrieval."""
import numpy as np
import pandas as pd
from context40 import ROOT,INNER,OUTER
from views40 import attach,features,donor_indices

def main():
    dest=ROOT/'results'
    assert (dest/'rankings.npz').is_file()
    desc=features().numpy();rows_out=[]
    for partition,rows in [('training',[r for r in attach(INNER,True) if r['pairs'] is not None]),
                            ('held_hard',[r for r in attach([OUTER],True) if r['condition']=='hard'])]:
        donors=donor_indices(rows)
        for r,j in zip(rows,donors):
            q=rows[j]
            a,_,ma=r['target'];b,_,mb=q['target'];t=a[ma];d=b[mb]
            row=dict(split=partition,path=r['path'],draw=r['draw'],condition=r['condition'],
                abs_path_size_difference=abs(r['size']-q['size']),true_in_shortlist=np.isin(t,r['pool']).sum(),
                shared_target_proteins=len(np.intersect1d(t,d)),donor_overlaps_query=int(np.isin(d,r['obs']).any()))
            for k,n in enumerate(('function','interaction')):
                # Convert scaled log features back to natural-log units.
                row[n+'_abs_mean_log_count_difference']=8*abs(desc[t,64+k].mean()-desc[d,64+k].mean())
            rows_out.append(row)
    pd.DataFrame(rows_out).to_csv(dest/'donor_audit.csv.gz',index=False)
if __name__=='__main__':
    main()
