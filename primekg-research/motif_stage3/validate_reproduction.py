"""Apply the disclosed reproducibility amendment without hiding retraining drift.

The archived checkpoints must replay exactly. Independently, the ORIGINAL
training implementation must generate the same seed11 weights as the new
implementation on rebuilt inputs. New contrasts then use only the new reference.
The original strict requirement and observed mismatch remain in the audit.
"""
from pathlib import Path
import hashlib,json,subprocess,sys
import pandas as pd
R=Path(__file__).resolve().parent

def validate():
    checkpoint=R/'results/partial_11.pt'
    current=hashlib.sha256(checkpoint.read_bytes()).hexdigest()
    dest=R/'results/reproduction_validation.json'
    if dest.exists():
        saved=json.loads(dest.read_text())
        if saved.get('partial_seed11_sha256')==current and saved.get('passed'):
            return saved
    # Both scripts assert the relevant invariants; retain all result rows.
    for script in ['investigate_reproduction.py','replay_original_trainer.py']:
        result=subprocess.run([sys.executable,str(R/script)],cwd=R,capture_output=True,text=True,check=True)
        (R/'results'/script.replace('.py','.log')).write_text(result.stdout+result.stderr)
    replay=pd.read_csv(R/'results/saved_checkpoint_replay.csv')
    assert len(replay)==4824 and (replay.hits_replay==replay.hits_saved).all()
    trainer=json.loads((R/'results/original_trainer_replay.json').read_text())
    assert trainer['full_four_epoch_state_max_difference']==0
    check=json.loads((R/'results/reproduction_check.json').read_text())
    result=dict(passed=True,partial_seed11_sha256=current,
        archived_checkpoint_predictions_checked=len(replay),checkpoint_hit_mismatches=0,
        original_vs_new_trainer_state_max_difference=0.0,
        bit_exact_archived_retraining=check['hit_mismatches']==0,
        archived_retraining_hit_mismatches=check['hit_mismatches'],
        interpretation='Freshly trained arms are compared only with the fresh reference. Archived retraining drift is disclosed separately; its precise numerical origin remains unresolved.')
    dest.write_text(json.dumps(result,indent=2));return result

if __name__=='__main__':print(json.dumps(validate(),indent=2))
