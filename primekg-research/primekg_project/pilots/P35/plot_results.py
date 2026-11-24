"""Render a compact forest plot from persisted comparison tables."""
from pathlib import Path
import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator
import pandas as pd

root=Path(os.getenv('P35_RESULTS_DIR',Path(__file__).resolve().parent/'results'))
primary=pd.read_csv(root/'contrasts.csv')
six=pd.read_csv(root/'six_view'/'contrasts.csv')
def row(d,c,l,r):
    return d[(d.condition==c)&(d.left==l)&(d.right==r)].iloc[0]
p=primary[primary.passes=='mean']
fig,axes=plt.subplots(1,2,figsize=(9.2,3.9))
for ax,records,title in [
    (axes[0],[(row(p,c,'separate_paired','separate_ordinary'),label) for c,label in [('hard','One incorrect clue'),('clean','Five genuine clues')]],
     'Paired vs ordinary training\nSource-preserving P34b model'),
    (axes[1],[(row(six,c,'learned','full'),label) for c,label in [('hard','One incorrect clue'),('clean','Five genuine clues')]],
     'Learned six views vs full view\nNew GNN, same training')]:
    ax.axvline(0,color='#7d8387',ls='--',lw=.85)
    for k,(r,label) in enumerate(records):
        y=1-k
        ax.plot([r.low,r.high],[y,y],color='#17647a',lw=2.8,solid_capstyle='round')
        ax.plot(r.estimate,y,'o',color='#103d50',ms=7)
        ax.annotate(f'{r.estimate:+.2f} [{r.low:+.2f}, {r.high:+.2f}]',(r.estimate,y),
                    xytext=(0,13),textcoords='offset points',ha='center',fontsize=9)
    ax.set_yticks([0,1],['Five genuine clues','One incorrect clue'],fontsize=9)
    ax.set_ylim(-.43,1.53);ax.set_title(title,loc='left',fontsize=11,fontweight='bold')
    ax.xaxis.set_major_locator(MaxNLocator(nbins=5));ax.set_xlabel('Recall@20 difference (percentage points)',fontsize=9)
    ax.spines[['top','left','right']].set_visible(False);ax.tick_params(axis='y',length=0)
lo=min(ax.get_xlim()[0] for ax in axes);hi=max(ax.get_xlim()[1] for ax in axes)
for ax in axes: ax.set_xlim(lo,hi)
fig.subplots_adjust(top=.78,bottom=.25,wspace=.62,left=.17,right=.97)
fig.text(.02,.04,'132 pathways in 88 groups. Intervals resample overlap groups conditional on the fitted models.\nLeft: three seeds and three matched training lengths. Right: one seed and five passes.',fontsize=8,color='#41515a')
fig.savefig(root/'comparisons.png',dpi=170,facecolor='white')
