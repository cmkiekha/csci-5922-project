"""Execute the teaching notebook against saved CSVs, without fitting models."""
from pathlib import Path
import os, sys, json, shutil
import nbformat
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output

root=Path(__file__).resolve().parent
path=root/'PrimeKG_MOTIF_Results_Tutorial.ipynb'
nb=nbformat.read(path,as_version=4)
os.chdir(root)
# Execute cells through an in-process IPython shell. This environment does not
# permit the socket creation required by a separate Jupyter kernel. The cells
# are still actually executed; outputs are captured, not manually invented.
shell=InteractiveShell.instance()
count=0
for cell in nb.cells:
    if cell.cell_type!='code':continue
    count+=1
    with capture_output() as captured:
        result=shell.run_cell(cell.source,store_history=True)
    if result.error_before_exec or result.error_in_exec:
        raise RuntimeError(f'Notebook cell {count} failed') from (result.error_before_exec or result.error_in_exec)
    cell.execution_count=count;cell.outputs=[]
    if captured.stdout:cell.outputs.append(nbformat.v4.new_output('stream',name='stdout',text=captured.stdout))
    if captured.stderr:cell.outputs.append(nbformat.v4.new_output('stream',name='stderr',text=captured.stderr))
    for output in captured.outputs:
        cell.outputs.append(nbformat.v4.new_output('display_data',data=output.data,metadata=output.metadata))
assert not any(o.output_type=='error' for c in nb.cells if c.cell_type=='code' for o in c.outputs)
nb.metadata['kernelspec']={'name':'python3','display_name':'Python 3','language':'python'}
nbformat.write(nb,path)
shutil.copy2(path,root/'deliverables'/path.name)
(root/'results/notebook_validation.json').write_text(json.dumps(dict(
    executed_code_cells=count,errors=0,method='In-process IPython execution with captured rich outputs; separate kernel sockets unavailable.',
    training_performed=False,reserved_predictions=0),indent=2))
print('Notebook executed successfully; no training or reserved evaluation performed.')
