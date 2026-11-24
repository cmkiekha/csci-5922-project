"""Rebuild and score each proposed candidate list with the same fixed P31-B ranker."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from retriever import ARMS, CACHE, HERE, OUT, SEEDS, SetRetriever, data, episode, features, incidence, ordering, retrieval

sys.path.insert(0, str(HERE.parent/'P35'))
from reference import B, evidence, fusion, load_reference, p33
from omission import backbone_scores


def queries_for_path():
    return [(i,c) for i in range(20,24) for c in ('hard','clean')] + [(20,'omit4'),(20,'omit3')]


def sort_score(score, ids, tie):
    return ids[np.lexsort((tie[ids],-score[ids].astype('float64')))]


@torch.no_grad()
def rank_list(kg, clues, m, rule, candidates, seeds, frozen, return_scores=False):
    motif,nets,scorers = frozen
    cand = np.sort(candidates)
    graph = B.query_graph(kg,np.r_[clues,cand],m,support=range(len(clues)))
    adj = B.adjacencies(graph)
    view = B.frozen_view(motif,graph,adj,'motif')
    ev = evidence.scale(evidence.counts(kg,clues,cand,m))
    parts = {k:rule[k][cand].astype('float32') for k in ('vote','walk')}
    results = {}
    for seed in seeds:
        parts['motif'] = backbone_scores(nets[seed],view,adj,len(clues),len(cand)).numpy()
        table = fusion.features(parts,p33.SOURCES,kg.tie[cand])
        sc = p33.scorer_score(scorers[seed],table,ev,np.ones(len(clues)))
        order = np.lexsort((kg.tie[cand],-sc.astype('float64')))
        results[seed] = (cand[order], sc[order]) if return_scores else cand[order]
    return results


@torch.no_grad()
def evaluate_chunk(chunk):
    torch.set_num_threads(1)
    kg = data.load()
    paths = np.sort(kg.train[kg.train_fold==0])
    assert len(paths)==132
    frozen = load_reference()
    models = {}
    for mode in ('set','additive'):
        for seed in SEEDS:
            model = SetRetriever(mode)
            state = torch.load(CACHE/f'{mode}_{seed}.pt',weights_only=True)
            assert state['mode']==mode and state['seed']==seed
            model.load_state_dict(state['weights'])
            models[mode,seed] = model.eval()
    all_ids = np.arange(len(kg.cand))
    if len(all_ids)>np.iinfo('int16').max:
        raise ValueError('Candidate IDs no longer fit the export format.')
    rows, rankings = [], []
    for u in paths[chunk::12]:
        m = incidence(kg,u)
        for draw,condition in queries_for_path():
            clues,excluded,hidden = episode(kg,u,draw,condition)
            rule = retrieval.retrieve(kg,clues,m)
            current = ordering(kg,rule,excluded)
            raw = features(kg,m,clues,rule,all_ids)
            x = torch.from_numpy(raw)
            assert np.array_equal(np.sort(current[:256]),retrieval.wide_pool(kg,rule,excluded))
            # The secondary key is the current selector's deterministic order.
            cooc = raw[current,5:].sum(1,dtype=np.float64)
            cooc_list = current[np.argsort(-cooc,kind='stable')[:256]]
            common = {'current':rank_list(kg,clues,m,rule,current[:256],SEEDS,frozen),
                      'cooccurrence':rank_list(kg,clues,m,rule,cooc_list,SEEDS,frozen)}
            counts = np.asarray(m[:,clues].sum(1)).ravel()
            for seed in SEEDS:
                selected = {name:result[seed] for name,result in common.items()}
                learned = {}
                for mode in ('set','additive'):
                    score = models[mode,seed](x).numpy()
                    learned[mode] = sort_score(score,current,kg.tie)
                prefix = current[:192]
                hybrid = np.r_[prefix,learned['set'][~np.isin(learned['set'],prefix)][:64]]
                for arm,candidates in [('set',learned['set'][:256]),('additive',learned['additive'][:256]),
                                       ('protected',hybrid)]:
                    selected[arm] = rank_list(kg,clues,m,rule,candidates,(seed,),frozen)[seed]
                ref = selected['current']
                for arm in ARMS:
                    ranking = selected[arm]
                    assert len(np.unique(ranking))==len(ranking)==256 and not np.intersect1d(ranking,excluded).size
                    recorded = np.isin(ranking,hidden)
                    ref_recorded = np.isin(ref,hidden)
                    added = ~np.isin(ranking,ref)
                    lost = ~np.isin(ref,ranking)
                    new20 = np.setdiff1d(ranking[:20],ref[:20])
                    lost20 = np.setdiff1d(ref[:20],ranking[:20])
                    rows.append(dict(path=int(kg.ids[u]),group=int(kg.groups[u]),draw=draw,condition=condition,
                        seed=seed,arm=arm,den=len(hidden),retrieved=int(recorded.sum()),hits=int(recorded[:20].sum()),
                        added_candidates=int(added.sum()),added_recorded=int((added&recorded).sum()),
                        displaced_recorded=int((lost&ref_recorded).sum()),entrants_top20=int((added&recorded)[:20].sum()),
                        displaced_old_top20=int((lost&ref_recorded)[:20].sum()),
                        new_hits=len(np.intersect1d(new20,hidden)),lost_hits=len(np.intersect1d(lost20,hidden)),
                        active_sets=int((counts>0).sum()),multi_clue_sets=int((counts>=2).sum())))
                    rankings.append(ranking.astype('int16'))
    dest = CACHE/f'eval_{chunk}.npz'
    np.savez_compressed(dest,ranking=np.stack(rankings))
    pd.DataFrame(rows).to_csv(CACHE/f'eval_{chunk}.csv.gz',index=False,compression={'method':'gzip','mtime':0})


if __name__=='__main__':
    evaluate_chunk(int(sys.argv[2]))
