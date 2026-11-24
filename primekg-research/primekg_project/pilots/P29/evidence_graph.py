"""Label-free construction of explicit-record graphs for P29.

IDs identify shared objects only; they are never numerical node features.
Each path includes its source protein, type, weight and all canonical records.
This module has no dependency on MOTIF, PrimeKG caches, or answer labels.
"""
from __future__ import annotations
from collections import defaultdict
import hashlib
import json
import numpy as np

PATH_TYPES = ('P', 'PP', 'F', 'M', 'PF', 'FP', 'PM', 'MP')
FEATURE_NAMES = ([f'weight_{t}' for t in PATH_TYPES] +
                 [f'max_clue_weight_{t}' for t in PATH_TYPES] +
                 [f'record_count_{t}' for t in ('interaction','function','membership')] +
                 [f'entity_count_{t}' for t in ('protein','function','pathway')] +
                 [f'top_record_fraction_{t}' for t in ('interaction','function','membership')] +
                 [f'effective_records_{t}' for t in ('interaction','function','membership')] +
                 ['path_count', 'supported_clue_fraction'])

def canonical(record):
    k, a, b = map(int, record)
    if k not in (0, 1, 2) or min(a, b) < 0:
        raise ValueError('Invalid record')
    if k == 0:
        if a == b: raise ValueError('Self interaction')
        a, b = min(a,b), max(a,b)
    return k, a, b

def endpoints(record):
    """Entity types: 0 protein, 1 function, 2 pathway; five endpoint roles."""
    k,a,b = canonical(record)
    if k == 0: return ((0,a),0), ((0,b),0)
    if k == 1: return ((0,a),1), ((1,b),2)
    return ((2,a),3), ((0,b),4)

def validate_paths(clues, candidate, paths, forbidden_memberships=()):
    """Require complete simple paths and reject forbidden pathway records."""
    clues = list(map(int, clues)); forbidden = set(map(int, forbidden_memberships))
    if len(clues) != 5 or len(set(clues)) != 5 or int(candidate) in clues:
        raise ValueError('Expected five distinct clues and a different candidate')
    expected = [(0,), (0,0), (1,1), (2,2), (0,1,1), (1,1,0), (0,2,2), (2,2,0)]
    for p in paths:
        if int(p['source']) not in clues or not np.isfinite(p['weight']) or p['weight'] < 0:
            raise ValueError('Invalid path source/weight')
        if not 0 <= int(p['type']) < 8: raise ValueError('Unknown path type')
        recs = [canonical(r) for r in p['records']]
        if tuple(r[0] for r in recs) != expected[int(p['type'])]:
            raise ValueError('Path type and records disagree')
        here = (0,int(p['source'])); seen = {here}
        for r in recs:
            if r[0] == 2 and r[1] in forbidden:
                raise ValueError('Forbidden membership record')
            a,b = [e for e,_ in endpoints(r)]
            if here == a: here = b
            elif here == b: here = a
            else: raise ValueError('Disconnected path')
            if here in seen: raise ValueError('Non-simple path')
            seen.add(here)
        if here != (0,int(candidate)): raise ValueError('Path does not reach candidate')

def path_key(p):
    return (int(p['source']), int(p['type']), tuple(canonical(r) for r in p['records']))

def retain_paths(paths, cap=4):
    """Two heaviest plus stable-hash remainder per source/type, labels unused."""
    cells = defaultdict(dict)
    for p in paths:
        q = dict(source=int(p['source']), type=int(p['type']), weight=float(p['weight']),
                 records=[list(canonical(r)) for r in p['records']])
        key = path_key(q)
        if key in cells[key[:2]]: raise ValueError('Duplicate enumerated path')
        cells[key[:2]][key] = q
    kept = []
    for cell in sorted(cells):
        ordered = sorted(cells[cell].values(), key=lambda p: (-p['weight'], path_key(p)))
        n_top = min(2,cap)
        rest = sorted(ordered[n_top:], key=lambda p: hashlib.sha256(repr(path_key(p)).encode()).hexdigest())
        kept.extend(ordered[:n_top] + rest[:max(0,cap-n_top)])
    return sorted(kept,key=path_key)

def descriptors(clues, paths):
    """30 invariant descriptors; all arms receive this same structural summary."""
    ci = {int(c):i for i,c in enumerate(clues)}
    weights = np.zeros((5,8),dtype=float); through = defaultdict(float); entities = set()
    for p in paths:
        w = float(p['weight']); weights[ci[int(p['source'])], int(p['type'])] += w
        for r in map(canonical,p['records']):
            through[r] += w
            entities.update(e for e,_ in endpoints(r))
    counts = [sum(r[0]==k for r in through) for k in range(3)]
    ec = [sum(e[0]==k for e in entities) for k in range(3)]
    frac, effective = [], []
    for k in range(3):
        v = np.array([w for r,w in through.items() if r[0]==k],dtype=float)
        total = v.sum()
        frac.append(float(v.max()/total) if total > 0 else 0.)
        effective.append(float(total**2/(v@v)) if total > 0 else 0.)
    result = np.r_[np.log1p(weights.sum(0)), np.log1p(weights.max(0)), np.log1p(counts),
                   np.log1p(ec), frac, np.log1p(effective), np.log1p(len(paths)),
                   np.count_nonzero(weights.sum(1))/5]
    assert len(result)==len(FEATURE_NAMES)==30
    return result.astype(np.float32)

def build_graph(clues, candidate, paths, unrolled=False):
    """Six node types, two role flags, ten directed incidence roles.

    Unrolling copies both facts and intermediate entities by path. It preserves
    roots and full paths, and isolates the benefit of cross-path sharing jointly.
    """
    validate_paths(clues,candidate,paths)
    roots = {(0,int(c)) for c in clues} | {(0,int(candidate))}
    # Preserve which particular records carry weight. The unrolled control gets
    # exactly the same canonical-object attributes on every copied node.
    mass=defaultdict(float); total=sum(float(p['weight']) for p in paths)
    for p in paths:
        seen=set()
        for rec in map(canonical,p['records']):
            seen.add(('fact',*rec))
            seen.update(('entity',*e) for e,_ in endpoints(rec))
        for key in seen: mass[key]+=float(p['weight'])
    keys, features, edges, lookup, facts = [], [], set(), {}, []
    def node(key, kind, entity=None):
        if key not in lookup:
            lookup[key] = len(keys); keys.append(key)
            x = np.zeros(9,dtype=np.float32); x[kind] = 1
            x[6] = float(entity in {(0,int(c)) for c in clues})
            x[7] = float(entity == (0,int(candidate)))
            x[8] = mass[key[:-1]]/total if total > 0 else 0.
            features.append(x)
            if kind >= 3: facts.append(lookup[key])
        return lookup[key]
    def entity_node(e,p):
        suffix = p if unrolled and e not in roots else -1
        return node(('entity',*e,suffix),e[0],e)
    clue_nodes = [entity_node((0,int(c)),-1) for c in clues]
    target = entity_node((0,int(candidate)),-1)
    for i,p in enumerate(sorted(paths,key=path_key)):
        for rec in map(canonical,p['records']):
            fact = node(('fact',*rec,i if unrolled else -1),3+rec[0])
            for e,role in endpoints(rec):
                v = entity_node(e,i)
                edges.add((v,fact,role)); edges.add((fact,v,role+5))
    e = np.array(sorted(edges),dtype=np.int64).reshape(-1,3)
    return dict(x=np.stack(features), src=e[:,0], dst=e[:,1], role=e[:,2],
                clues=np.asarray(clue_nodes), target=target, facts=np.asarray(facts,dtype=np.int64), keys=keys)

def evidence_hash(clues,candidate,paths):
    payload = dict(clues=sorted(map(int,clues)),candidate=int(candidate),paths=sorted(paths,key=path_key))
    return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
