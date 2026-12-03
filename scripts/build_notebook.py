"""Build the reviewable Kaggle companion with nbformat, no embedded credentials."""

from pathlib import Path
from textwrap import dedent

import nbformat as nbf


def build():
    notebook = nbf.v4.new_notebook()
    cells = []

    def markdown(text):
        cells.append(nbf.v4.new_markdown_cell(dedent(text).strip()))

    def code(text, tags=None):
        cell = nbf.v4.new_code_cell(dedent(text).strip())
        if tags:
            cell.metadata["tags"] = tags
        cells.append(cell)

    markdown("""
    # CellGemma-StressTest: Kaggle BF16 companion

    ## Goal
    Generate real CellGemma predictions on a compatible GPU and evaluate them
    against a training-only mean-shift baseline. The default mode is an **offline
    synthetic software check**, not a model benchmark. Real BF16 mode is opt-in.

    No Kaggle run or real-model result is claimed by this unexecuted template.
    A T4/P100 allocation does not meet this notebook's native-BF16 requirement.
    Inspect [the official inference guide](https://gemma.ai/models/cellgemma/inference/)
    and the attached project's `docs/KAGGLE.md` and `docs/DATA_CONTRACT.md`.

    ### Key assumptions
    One compatible assay/processing scale per study bundle; training-only global
    prior; a matched decoder with an explicit compatibility rationale. Checkpoint
    exposure labels are evidence-backed declarations, not inferred from this split.
    Weighted pathway response scores are not GSEA or calibrated PROGENy activity.
    """)
    markdown("""
    ## Setup
    Attach the allowlisted project archive and your study bundle. Set actual
    Kaggle input mount paths below. If model authentication is required, add
    `HF_TOKEN` in Kaggle Secrets; do not paste it into source. No token is logged.
    Leave `RUN_BF16=False` for the synthetic smoke test.
    """)
    code("""
    import os
    from pathlib import Path
    from datetime import datetime, timezone

    RUN_BF16 = False
    INSTALL_DEPENDENCIES = False
    PROJECT_ARCHIVE = Path('/kaggle/input/cellgemma-stresstest-code/kaggle-upload.zip')
    PROJECT_ROOT = Path(os.environ.get('CG_STRESSTEST_PROJECT_ROOT', '/kaggle/working/CellGemma-StressTest'))
    BUNDLE_PATH = Path(os.environ.get('CG_STRESSTEST_BUNDLE', '/kaggle/input/cellgemma-study/bundle'))
    BASE_WORK_DIR = Path(os.environ.get('CG_STRESSTEST_WORKDIR', '/kaggle/working/cellgemma-stresstest'))
    RUN_LABEL = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    WORK_DIR = BASE_WORK_DIR / RUN_LABEL
    MODEL_ID = 'google/cellgemma-e4b'
    REQUESTED_REVISION = 'main'  # Resolved to an immutable SHA before any weight download.
    DECODER_NAME = 'tahoe'
    ASSAY_COMPATIBILITY = ''  # Required in real mode: document processing, assay and decoder compatibility.
    SEED = 42
    MAX_NEW_TOKENS = 8192
    BOOTSTRAP_SAMPLES = 2000
    """, ["parameters"])
    markdown("""
    ### 1. Load project and dependencies
    Extraction rejects unsafe paths. The project archive must contain only
    reviewed source files; the packaging utility never includes credential files.
    Dependency installation is optional and explicit. If you enable it, restart
    the session after installation before importing changed libraries.
    """)
    code("""
    import sys
    import subprocess
    import zipfile

    if not (PROJECT_ROOT / 'src' / 'cellgemma_stresstest').is_dir():
        if not PROJECT_ARCHIVE.is_file():
            raise FileNotFoundError('Attach the project archive and set PROJECT_ARCHIVE or PROJECT_ROOT.')
        PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(PROJECT_ARCHIVE) as archive:
            root = PROJECT_ROOT.resolve()
            for name in archive.namelist():
                target = (root / name).resolve()
                if root not in target.parents:
                    raise ValueError('Archive contains a path outside the project directory')
            archive.extractall(PROJECT_ROOT)
    if INSTALL_DEPENDENCIES:
        requirements = ['numpy>=1.24', 'scipy>=1.10', 'rdkit>=2023.9']
        if RUN_BF16:
            requirements += ['transformers>=5.25,<6', 'accelerate>=1', 'safetensors>=0.4', 'huggingface_hub>=0.33']
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', '-U', *requirements])
        raise RuntimeError('Dependencies installed. Restart session, set INSTALL_DEPENDENCIES=False, then Run All.')
    sys.path.insert(0, str(PROJECT_ROOT / 'src'))
    WORK_DIR.mkdir(parents=True, exist_ok=False)
    """)
    markdown("""
    ## Steps
    ### 2. Check the runtime before any model download
    In BF16 mode this checks native support, free memory budgets and installed
    `gemma4_text` architecture support. Failure stops the run. The notebook never
    silently switches to FP16, 4-bit quantization, or CPU/disk offload.
    """)
    code("""
    from cellgemma_stresstest.data import write_json
    from cellgemma_stresstest.evaluate import environment

    write_json(WORK_DIR / 'environment.json', environment())
    if RUN_BF16:
        from cellgemma_stresstest.runtime import preflight
        runtime = preflight()
        write_json(WORK_DIR / 'preflight.json', runtime)
        print({'ready': runtime['ready'], 'devices': runtime.get('devices', []), 'reasons': runtime['reasons']})
        if not runtime['ready']:
            raise RuntimeError('Native BF16 preflight failed. See preflight.json; no model was downloaded.')
        if not ASSAY_COMPATIBILITY.strip():
            raise ValueError('Set ASSAY_COMPATIBILITY with the measured-assay/decoder rationale.')
        if not DECODER_NAME.replace('_', '').replace('-', '').isalnum():
            raise ValueError('DECODER_NAME must be a single decoder directory name.')
    else:
        print('Offline synthetic mode: no model download, no GPU benchmark.')
    """)
    markdown("""
    ### 3. Validate data or create a labeled synthetic fixture
    No external dataset is assumed to be independent of checkpoint training.
    Real mode requires a measured study bundle prepared with the data contract.
    """)
    code("""
    from cellgemma_stresstest.data import load_bundle, bundle_hashes
    from cellgemma_stresstest.demo import make_demo

    if not RUN_BF16:
        BUNDLE_PATH = make_demo(WORK_DIR / 'synthetic_bundle', SEED)
    bundle = load_bundle(BUNDLE_PATH)
    if RUN_BF16 and bundle.manifest['evidence_kind'] != 'measured':
        raise ValueError('Real BF16 study mode requires a measured bundle; synthetic data are for the offline check.')
    write_json(WORK_DIR / 'bundle_provenance.json', {
        'manifest': bundle.manifest, 'input_hashes': bundle_hashes(bundle),
        'n_genes': len(bundle.genes), 'n_conditions': len(bundle.conditions),
    })
    print({'dataset': bundle.manifest['dataset_id'], 'evidence': bundle.manifest['evidence_kind'],
           'genes': len(bundle.genes), 'conditions': len(bundle.conditions)})
    """)
    markdown("""
    ### 4. Resolve a pinned snapshot and run BF16 inference
    Only model/tokenizer files and the selected decoder are downloaded. The
    decoder is evaluated in float32 on CPU, matching the reference reconstruction
    pattern; the language model is unquantized BF16 on compatible GPU device(s).
    A global prior fitted only to this study's training conditions is used in
    both model prompts and the comparator. This is not the paper's full protocol.
    """)
    code("""
    if RUN_BF16:
        from huggingface_hub import HfApi, snapshot_download
        from cellgemma_stresstest.inference import infer

        hf_token = None
        if os.environ.get('KAGGLE_KERNEL_RUN_TYPE'):
            try:
                from kaggle_secrets import UserSecretsClient
                hf_token = UserSecretsClient().get_secret('HF_TOKEN')
            except Exception:
                pass  # Public access may work without a token; no credential error details are printed.
        resolved = HfApi(token=hf_token).model_info(MODEL_ID, revision=REQUESTED_REVISION).sha
        snapshot = Path(snapshot_download(
            MODEL_ID, revision=resolved, token=hf_token,
            allow_patterns=['config.json', 'generation_config.json', 'tokenizer*',
                            'special_tokens_map.json', 'model*.safetensors',
                            'model.safetensors.index.json', f'decoders/{DECODER_NAME}/*'],
        ))
        del hf_token
        write_json(WORK_DIR / 'snapshot_provenance.json', {'model_id': MODEL_ID, 'resolved_revision': resolved})
        PREDICTIONS_PATH = WORK_DIR / 'predictions.npz'
        infer(BUNDLE_PATH, snapshot, snapshot / 'decoders' / DECODER_NAME, PREDICTIONS_PATH,
              model_revision=resolved, decoder_id=DECODER_NAME, decoder_revision=resolved,
              assay_compatibility=ASSAY_COMPATIBILITY, seed=SEED, max_new_tokens=MAX_NEW_TOKENS)
    else:
        PREDICTIONS_PATH = BUNDLE_PATH / 'predictions.npz'
    """)
    markdown("""
    ### 5. Evaluate and inspect the report
    Test predictions must cover every test control exactly once and match the
    input hashes. Compound bootstrap intervals are conditional on this study.
    Open the condition and pathway CSVs alongside the HTML report; a plausible
    pathway label is not independent biological validation.
    """)
    code("""
    from cellgemma_stresstest.evaluate import evaluate
    from IPython.display import HTML, display

    EVALUATION_DIR = WORK_DIR / 'evaluation'
    summary = evaluate(BUNDLE_PATH, PREDICTIONS_PATH, EVALUATION_DIR,
                       bootstrap=BOOTSTRAP_SAMPLES, seed=SEED,
                       skip_chemistry=not RUN_BF16)
    display(HTML((EVALUATION_DIR / 'report.html').read_text(encoding='utf-8')))
    """)
    markdown("""
    ## Checks
    The software check verifies schema/provenance consistency and computation.
    It does not establish decoder transfer, checkpoint independence, biology,
    toxicity, or clinical utility. A successful real run is a measured study
    evaluation, not necessarily external validation.
    """)
    code("""
    import shutil

    assert summary['n_test_conditions'] > 0
    assert (EVALUATION_DIR / 'coverage.csv').is_file()
    assert summary['prediction']['prediction_origin'] != 'synthetic' or not RUN_BF16
    # Copy only known prediction artifacts; no model cache or token is archived.
    for suffix in ('.npz', '.metadata.json', '.raw.jsonl'):
        source = PREDICTIONS_PATH.with_suffix(suffix)
        destination = WORK_DIR / source.name
        if source.is_file() and source.resolve() != destination.resolve():
            shutil.copy2(source, destination)
    artifact_zip = Path(shutil.make_archive(str(WORK_DIR) + '-artifacts', 'zip', WORK_DIR))
    print('Completed:', 'real BF16 study evaluation' if RUN_BF16 else 'synthetic software check')
    print('Download artifact:', artifact_zip)
    """)
    markdown("""
    ## Next steps
    Review the exposure audit, assay/decoder compatibility, missing pathway genes,
    weak responses, and compound counts before interpreting any model advantage.
    Audit a real dataset before claiming chemical novelty. Evaluate additional
    generation seeds separately; do not count them as biological replicates.
    No Kaggle upload, publication, or competition submission is performed here.
    """)
    notebook.cells = cells
    notebook.metadata = {
        "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
        "language_info": {"name": "python"},
    }
    nbf.validate(notebook)
    output = Path(__file__).resolve().parents[1] / "notebooks" / "cellgemma_stresstest_kaggle.ipynb"
    output.parent.mkdir(exist_ok=True)
    nbf.write(notebook, output)
    print(f"Built and format-validated {output}")


if __name__ == "__main__":
    build()
