"""Label all gained and lost recorded members at a fixed seed and endpoint for inspection."""
import pandas as pd
from reference import C,data
from train import OUT


def parse(ids):
    return {int(i) for i in str(ids).split()}


def main():
    kg=data.load()
    names=pd.read_csv(C.NAMES).set_index('index').name.to_dict()
    lookup={int(kg.ids[u]):u for u in kg.train if kg.folds[u]==0}
    primary=pd.read_csv(OUT/'ordinary_predictions.csv.gz',keep_default_na=False)
    primary=primary[(primary.seed==11)&(primary.passes==15)&(primary.arm=='separate')]
    six=pd.read_csv(OUT/'six_view'/'ordinary_predictions.csv.gz',keep_default_na=False)
    cases=[]
    for study,df,col,left,right in [('P35_pass15',primary,'mode','paired','ordinary'),
                                    ('six_view_pass5',six,'readout','learned','full')]:
        x=df.pivot(index=['path','group','draw','condition'],columns=col,values='recovered')
        for (pid,group,d,condition),row in x.iterrows():
            l,r=parse(row[left]),parse(row[right])
            if l==r: continue
            q=data.make_query(kg,lookup[pid],d,condition)
            clues=' '.join(str(names[int(kg.cand[j])]) for j in q.clues)
            for change,members in [('gained',l-r),('lost',r-l)]:
                for i in sorted(members):
                    cases.append(dict(study=study,seed=11,condition=condition,draw=d,group=group,path=pid,
                        pathway=names[pid],clues=clues,change=change,protein=names[int(kg.cand[i])],
                        protein_index=int(kg.cand[i]),compared=f'{left} versus {right}'))
    pd.DataFrame(cases).to_csv(OUT/'changed_proteins.csv',index=False)


if __name__=='__main__':
    main()
