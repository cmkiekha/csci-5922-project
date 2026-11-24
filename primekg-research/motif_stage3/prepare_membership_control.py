"""P19b follow-up: random deletion among PPI/function links only.

Specified after the initial P19 comparison to address the documented control
limitation. Preserves every background pathway-membership edge and query edge.
This is a development sensitivity analysis, not a prespecified primary result.
"""
import argparse,concurrent.futures,json,time
import pandas as pd,numpy as np,torch
import next_stage as n

def worker(record):
    if record['family']=='intact':return record['file'],None
    row=torch.load(n.CACHE/record['file'],weights_only=False)
    u=int(np.flatnonzero(n.pk.ids==row['path'])[0]);m,_=n.c.masked_membership(u,'train')
    proteins=np.r_[row['clues'],row['pool']]
    full=n.old.graph(proteins,row['active'],m,'hard')
    edited=n.random_deletion(full,record['family'],row['path'],row['draw'],preserve_membership=True)
    assert full.num_edges-edited.num_edges==record['family_edges_removed']
    # Identical endpoints and relation roles for every membership/query edge.
    for r in [0,3]:
        assert torch.equal(full.edge_index[:,full.edge_type==r],edited.edge_index[:,edited.edge_type==r])
    row['views']=[n.c.prefix(n._MODEL,edited)];row.pop('head_features')
    row.update(training_condition=record['family'],graph_nodes=edited.num_nodes,graph_edges=edited.num_edges)
    dest=n.file_for('train',u,row['draw'],'random_bio_drop');torch.save(row,dest)
    return record['file'],dest.name

def main(workers):
    frame=pd.read_csv(n.OUT/'manifest.csv');train=frame[frame.split=='train'];start=time.monotonic()
    with concurrent.futures.ProcessPoolExecutor(max_workers=workers,initializer=n.init_worker) as ex:
        pairs=list(ex.map(worker,train.to_dict('records'),chunksize=4))
    mapping=dict(pairs);frame['random_bio_drop_file']=frame.file.map(mapping)
    frame.to_csv(n.OUT/'manifest.csv',index=False)
    result=dict(training_queries=len(train),changed_graphs=sum(v is not None for v in mapping.values()),
        membership_edges_preserved=True,edge_counts_matched=True,seconds=time.monotonic()-start,
        scope='Follow-up sensitivity control after P19, not its original primary comparator')
    (n.OUT/'membership_control_preparation.json').write_text(json.dumps(result,indent=2));print(result)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--workers',type=int,default=4);a=p.parse_args();main(a.workers)
