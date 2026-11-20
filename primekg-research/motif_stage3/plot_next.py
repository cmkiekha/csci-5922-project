"""Figures read actual saved results; no illustrative performance values."""
from pathlib import Path
import pandas as pd,numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle,FancyArrowPatch
R=Path(__file__).resolve().parent;F=R/'figures';F.mkdir(exist_ok=True)
s=pd.read_csv(R/'results/summary.csv').set_index(['condition','arm']);c=pd.read_csv(R/'results/contrasts.csv').set_index(['condition','left','right']);seeds=pd.read_csv(R/'results/seed_summary.csv')
N={'partial':'Adapt last two GNN layers + head','head_only':'Adapt head only','family_drop':'Whole-family deletion training','random_drop':'Random deletion across link types','random_bio_drop':'Random deletion preserving memberships','static_gate':'Relation-only message weights','message_gate':'Node-dependent message weights'}
C={'partial':'#23567d','head_only':'#cb8032','family_drop':'#087f72','random_drop':'#929b9e','random_bio_drop':'#629eab','static_gate':'#9e7cb2','message_gate':'#67438a'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False})
def save(fig,name):
 fig.tight_layout();fig.savefig(F/(name+'.png'),dpi=190,bbox_inches='tight');fig.savefig(F/(name+'.svg'),bbox_inches='tight');plt.close(fig)

fig,ax=plt.subplots(figsize=(9,3))
for i,a in enumerate(['head_only','partial']):
 v=s.loc['hard',a].recall*100;ax.barh(i,v,color=C[a],height=.5);ax.text(v+.4,i,f'{v:.2f}%',va='center')
 vals=seeds[(seeds.condition=='hard')&(seeds.arm==a)].recall.values*100
 ax.scatter(vals,np.full(3,i),color='black',s=12,zorder=3)
ax.set_yticks([0,1],[N[a] for a in ['head_only','partial']]);ax.invert_yaxis();ax.set_xlim(0,56);ax.set_xlabel('Mean pathway Recall@20 (%)');ax.grid(axis='x',alpha=.12)
save(fig,'P18_head_and_graph')

fig,axes=plt.subplots(1,2,figsize=(10,3.6),sharey=True)
arms=['partial','random_drop','random_bio_drop','family_drop']
for ax,cond,title in zip(axes,['hard','missing_links'],['All evidence available at scoring','One link family absent at scoring']):
 for i,a in enumerate(arms):
  v=s.loc[cond,a].recall*100;ax.barh(i,v,color=C[a],height=.6);ax.text(v+.3,i,f'{v:.2f}',va='center',fontsize=10)
 ax.set_xlim(0,56);ax.set_title(title,fontsize=10);ax.set_xlabel('Recall@20 (%)');ax.grid(axis='x',alpha=.12)
axes[0].set_yticks(range(4),['Ordinary training','Random all links','Random PPI + function','Whole-family deletion']);axes[0].invert_yaxis()
save(fig,'P19_training_comparison')

entries=[('P18  GNN + head − head only','hard','partial','head_only'),('P19  Family − random all links','missing_links','family_drop','random_drop'),('P19b  Family − random PPI/function','missing_links','family_drop','random_bio_drop'),('P20  Adaptive gate − ordinary','hard','message_gate','partial'),('P20  Adaptive gate − relation only','hard','message_gate','static_gate')]
fig,ax=plt.subplots(figsize=(10,4.2))
for i,(label,cond,a,b) in enumerate(entries):
 row=c.loc[cond,a,b];v=row.difference*100;lo=row.low*100;hi=row.high*100
 ax.errorbar(v,i,xerr=[[v-lo],[hi-v]],fmt='o',capsize=4,color=C[a],lw=2)
 ax.text(max(hi,2.6)+.12,i,f'{v:+.2f}  [{lo:+.2f}, {hi:+.2f}]',va='center',fontsize=9)
ax.axvline(0,color='#6b777e',lw=1,ls='--');ax.set_yticks(range(len(entries)),[e[0] for e in entries]);ax.invert_yaxis();ax.set_xlim(-1.5,5.3);ax.set_xlabel('Difference in Recall@20 (percentage points)');ax.grid(axis='x',alpha=.12)
save(fig,'paired_intervals')

fig,ax=plt.subplots(figsize=(10,4.7))
order=['head_only','partial','family_drop','random_drop','random_bio_drop','static_gate','message_gate'];conds=['hard','clean','three_clues','no_ppi','no_functions']
v=np.array([[s.loc[k,a].recall*100 for k in conds] for a in order]);im=ax.imshow(v,cmap='YlGnBu',vmin=35,vmax=55,aspect='auto')
ax.set_xticks(range(5),['Hard clues\n4 + replacement','Clean clues\n5 members','Three clues','No protein\ninteractions','No function\nannotations']);ax.set_yticks(range(7),[N[a] for a in order]);ax.tick_params(length=0)
for i in range(7):
 for j in range(5):ax.text(j,i,f'{v[i,j]:.2f}%',ha='center',va='center',color='white' if v[i,j]>=48 else '#163044',fontsize=10)
fig.colorbar(im,ax=ax,label='Recall@20 (%)',fraction=.03,pad=.025)
save(fig,'all_conditions')

def box(ax,x,y,w,h,t,color='#ecf2f5',size=10):
 ax.add_patch(Rectangle((x,y),w,h,facecolor=color,edgecolor='#647a87',lw=1));ax.text(x+w/2,y+h/2,t,ha='center',va='center',fontsize=size)
def arrow(ax,a,b):ax.add_patch(FancyArrowPatch(a,b,arrowstyle='-|>',mutation_scale=13,color='#526873'))
fig,ax=plt.subplots(figsize=(11,4.6));ax.axis('off');ax.set(xlim=(0,12),ylim=(0,5))
box(ax,.1,3.4,2.7,1.0,'Incoming messages\nfor one relation type\nSummed at each node')
box(ax,.1,1.4,2.7,1.0,'Current node state\n+ relation description')
box(ax,3.9,1.4,3.1,1.0,'Small learned gate\n192 → 16 → 1','#e9e0f0')
box(ax,4.2,3.4,2.6,1.0,'Multiply incoming sum\nby learned coefficient','#e9e0f0')
box(ax,8.3,3.4,3.4,1.0,'Combine relation types\nUpdate the node\nContinue toward ranking')
arrow(ax,(2.8,3.9),(4.2,3.9));arrow(ax,(2.8,3.4),(4.6,2.4));arrow(ax,(2.8,1.9),(3.9,1.9));arrow(ax,(5.5,2.4),(5.5,3.4));arrow(ax,(6.8,3.9),(8.3,3.9))
ax.text(6,.65,'Inserted in entity layers 5 and 6. Coefficient = 2 × sigmoid(gate output).',ha='center',fontsize=11)
ax.text(6,.15,'Starts at 1 (no change). May vary by receiving node and relation. It is not a probability.',ha='center',fontsize=10)
save(fig,'message_gate_architecture')
print('Created five result and architecture figures.')
