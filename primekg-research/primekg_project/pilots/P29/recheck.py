"""Independently recompute top-20 hits from saved P29 candidate scores.

Uses Python tuple sorting rather than the runner's numpy lexsort. Rechecks
reported recall and saved denominators, not the neural forward pass or labels'
biological truth. Never reads development or reserved datasets.
"""
from pathlib import Path
import argparse,json
import numpy as np
import pandas as pd

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('runs',type=Path,nargs='+'); a=p.parse_args()
    checked=0
    for folder in a.runs:
        rows=pd.read_csv(folder/'query_scores.csv')
        for row in rows.itertuples():
            z=np.load(folder/row.score_file,allow_pickle=False)
            order=sorted(range(len(z['scores'])),key=lambda i:(-float(z['scores'][i]),float(z['tie'][i])))
            hit=sum(bool(z['labels'][i]) for i in order[:20]); den=int(z['hidden'])
            if hit!=int(row.hits) or den!=int(row.hidden) or abs(hit/den-row.recall)>1e-12:
                raise AssertionError(f'Metric mismatch in {row.score_file}')
            checked+=1
    print(json.dumps(dict(passed=True,rows_checked=checked,note='Saved-score metric recheck, not independent refitting.'),indent=2))

if __name__=='__main__': main()
