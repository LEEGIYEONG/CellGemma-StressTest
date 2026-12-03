"""Execute only the notebook's default offline synthetic path, never BF16/download mode."""

from pathlib import Path
import os
import argparse
import contextlib
import io

import nbformat


root = Path(__file__).resolve().parents[1]
output = root / "runs" / "notebook-check"
output.mkdir(parents=True, exist_ok=True)
notebook = nbformat.read(root / "notebooks" / "cellgemma_stresstest_kaggle.ipynb", as_version=4)
parameter_cell = next(cell for cell in notebook.cells if "parameters" in cell.metadata.get("tags", []))
if "RUN_BF16 = False" not in parameter_cell.source or "INSTALL_DEPENDENCIES = False" not in parameter_cell.source:
    raise ValueError("Offline check refuses notebook defaults that can download models or install dependencies")
os.environ["CG_STRESSTEST_PROJECT_ROOT"] = str(root)
os.environ["CG_STRESSTEST_WORKDIR"] = str(output / "artifacts")
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--kernel", action="store_true", help="Use a Jupyter kernel instead of in-process Python execution")
args = parser.parse_args()
if args.kernel:
    from nbclient import NotebookClient
    client = NotebookClient(notebook, timeout=180, kernel_name="python3", resources={"metadata": {"path": str(root)}})
    client.execute()
else:
    # A fresh namespace executes the notebook's plain Python cells in order.
    # Capture display outputs without requiring local Jupyter sockets/processes.
    import IPython.display
    original_display = IPython.display.display
    namespace = {"__name__": "__main__"}
    counter = 0
    try:
        for cell in notebook.cells:
            if cell.cell_type != "code":
                continue
            counter += 1
            outputs = []

            def capture_display(*objects, **kwargs):
                for value in objects:
                    data = {"text/plain": repr(value)}
                    if hasattr(value, "_repr_html_"):
                        data["text/html"] = value._repr_html_()
                    outputs.append(nbformat.v4.new_output("display_data", data=data, metadata={}))

            IPython.display.display = capture_display
            stdout, stderr = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                exec(compile(cell.source, f"notebook-cell-{counter}", "exec"), namespace)
            if stdout.getvalue():
                outputs.append(nbformat.v4.new_output("stream", name="stdout", text=stdout.getvalue()))
            if stderr.getvalue():
                outputs.append(nbformat.v4.new_output("stream", name="stderr", text=stderr.getvalue()))
            cell.outputs = outputs
            cell.execution_count = counter
    finally:
        IPython.display.display = original_display
    notebook.metadata["execution_validation"] = "Plain Python cells executed in order in-process; no Jupyter kernel launched"
destination = output / "cellgemma_stresstest_kaggle.executed.ipynb"
nbformat.write(notebook, destination)
print(f"Executed offline synthetic path top-to-bottom ({'Jupyter kernel' if args.kernel else 'in-process Python'}): {destination}")
