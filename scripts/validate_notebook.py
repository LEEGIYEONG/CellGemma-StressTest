"""Validate notebook structure and compile code without executing model/download cells."""

from pathlib import Path
import nbformat

root = Path(__file__).resolve().parents[1]
path = root / "notebooks" / "cellgemma_stresstest_kaggle.ipynb"
notebook = nbformat.read(path, as_version=4)
nbformat.validate(notebook)
count = 0
for index, cell in enumerate(notebook.cells):
    if cell.cell_type == "code":
        compile(cell.source, f"{path.name}:cell-{index}", "exec")
        count += 1
print(f"Notebook schema valid; {count} Python cells compile. Real GPU execution is not implied.")
