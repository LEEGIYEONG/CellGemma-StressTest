"""Prepare a standalone, real-input Kaggle GPU smoke notebook."""

from pathlib import Path
import argparse
import nbformat
from prepare_kaggle_kernel import prepare


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", type=Path, required=True)
args = parser.parse_args()
path = prepare(args.output)
existing = nbformat.read(path, as_version=4)
embedded = next(cell for cell in existing.cells if cell.cell_type == "code" and "_source_archive =" in cell.source)
notebook = nbformat.v4.new_notebook(metadata=existing.metadata)
notebook.cells = [
    nbformat.v4.new_markdown_cell("""# CellGemma Official BF16 GPU Smoke

Real model execution using Google's released Tahoe control sample, prior and decoder.
This is not a measured-response accuracy benchmark. T4 GPUs lack native BF16;
this notebook checks actual CUDA BF16 operations and records the distinction.
It never switches model dtype to FP16 or quantized weights.

External inputs come from [google/cellgemma-e4b](https://huggingface.co/google/cellgemma-e4b),
pinned to a resolved revision. See the [official inference guide](https://gemma.ai/models/cellgemma/inference/).
Model attention is set to eager for compatibility and reported in outputs.
"""),
    nbformat.v4.new_code_cell("""from pathlib import Path
PROJECT_ROOT = Path('/kaggle/working/CellGemma-StressTest')
OUTPUT = Path('/kaggle/working/official-bf16')
MAX_NEW_TOKENS = 8192
SEED = 42
"""),
    embedded,
    nbformat.v4.new_markdown_cell("## Check actual CUDA BF16 operations before model downloads"),
    nbformat.v4.new_code_cell("""import sys
sys.path.insert(0, str(PROJECT_ROOT / 'src'))
from cellgemma_stresstest.official_smoke import probe_bf16
probe = probe_bf16(OUTPUT)
if not probe['all_required_ops_pass']:
    raise RuntimeError('Assigned GPU/runtime cannot execute required BF16 operations. No precision fallback.')
"""),
    nbformat.v4.new_markdown_cell("## Install compatible model libraries, then load official external inputs"),
    nbformat.v4.new_code_cell("""import subprocess
subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--quiet', '--upgrade',
                       'transformers>=5.25,<6', 'accelerate>=1', 'safetensors>=0.4', 'huggingface_hub>=0.33'])
"""),
    nbformat.v4.new_markdown_cell("## Run the real BF16 model and reconstruct expression"),
    nbformat.v4.new_code_cell("""from cellgemma_stresstest.official_smoke import run_official_smoke
summary = run_official_smoke(OUTPUT, max_new_tokens=MAX_NEW_TOKENS, seed=SEED, probe=probe)
"""),
    nbformat.v4.new_markdown_cell("## Save outputs without model weights or credentials"),
    nbformat.v4.new_code_cell("""import shutil
archive = shutil.make_archive('/kaggle/working/official-bf16-artifacts', 'zip', OUTPUT)
print('Artifact ZIP:', archive)
print('Real BF16 model execution; no accuracy/clinical conclusion without treated ground truth.')
"""),
]
notebook.metadata['cellgemma_stresstest']['default_mode'] = 'official-real-input-bf16-gpu-smoke'
for i, cell in enumerate(notebook.cells):
    if cell.cell_type == 'code':
        compile(cell.source, f'gpu-smoke-cell-{i}', 'exec')
nbformat.validate(notebook)
nbformat.write(notebook, path)
print('Prepared real-input BF16 GPU notebook:', path)
