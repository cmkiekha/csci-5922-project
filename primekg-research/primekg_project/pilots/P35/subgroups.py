"""Post-hoc check for concentration in pathways that admitted a switch episode."""
import pandas as pd
from analyse import ROOT,interval


def main():
    d=pd.read_csv(ROOT/'per_pathway.csv').query("condition=='hard'").set_index(['path','group'])
    switch=pd.read_csv(ROOT/'switch_coverage.csv')
    anchors=set(switch.anchor)
    output=[]
    for name,part in [('can_form_switch',d[d.index.get_level_values('path').isin(anchors)]),
                      ('no_switch_partner',d[~d.index.get_level_values('path').isin(anchors)])]:
        delta=part.separate_paired-part.separate_ordinary
        output.append(dict(subgroup=name,paths=len(part),groups=part.index.get_level_values('group').nunique(),**interval(delta)))
    pd.DataFrame(output).to_csv(ROOT/'switch_anchor_subgroups.csv',index=False)


if __name__=='__main__':
    main()
