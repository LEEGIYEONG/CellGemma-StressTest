from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

from .data import load_bundle
from .demo import make_demo
from .evaluate import evaluate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="CellGemma-StressTest research evaluation CLI")
    commands = parser.add_subparsers(dest="command", required=True)
    demo = commands.add_parser("demo", help="Generate labeled synthetic fixture and run evaluation")
    demo.add_argument("--output", type=Path, required=True)
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--skip-chemistry", action="store_true")
    validate = commands.add_parser("validate", help="Validate an already preprocessed study bundle")
    validate.add_argument("bundle", type=Path)
    ingestion = commands.add_parser("import-counts", help="Convert reviewed raw counts and explicit cell/control metadata")
    ingestion.add_argument("source", type=Path, help="Raw counts .h5ad or .npz")
    ingestion.add_argument("--metadata", type=Path, required=True)
    ingestion.add_argument("--output", type=Path, required=True)
    ingestion.add_argument("--layer", default="X", help="H5AD raw count layer; default X, never auto-detected")
    ingestion.add_argument("--gene-column", help="H5AD var column of unique mapped symbols; default var_names")
    evaluation = commands.add_parser("evaluate", help="Evaluate complete test-control predictions")
    evaluation.add_argument("bundle", type=Path)
    evaluation.add_argument("--predictions", type=Path, required=True)
    evaluation.add_argument("--output", type=Path, required=True)
    evaluation.add_argument("--bootstrap", type=int, default=2000)
    evaluation.add_argument("--seed", type=int, default=42)
    evaluation.add_argument("--skip-chemistry", action="store_true")
    evaluation.add_argument("--pathway-zero-threshold", type=float, default=1e-6)
    commands.add_parser("preflight", help="Check native BF16 hardware and gemma4_text support; no downloads")
    inference = commands.add_parser("infer", help="BF16-only inference from a local CellGemma snapshot")
    inference.add_argument("bundle", type=Path)
    inference.add_argument("--model-directory", type=Path, required=True)
    inference.add_argument("--decoder-directory", type=Path, required=True)
    inference.add_argument("--output", type=Path, required=True)
    inference.add_argument("--model-revision", required=True)
    inference.add_argument("--decoder-id", required=True)
    inference.add_argument("--decoder-revision", required=True)
    inference.add_argument("--assay-compatibility", required=True)
    inference.add_argument("--seed", type=int, default=42)
    inference.add_argument("--max-new-tokens", type=int, default=8192)
    inference.add_argument("--allow-truncated", action="store_true")
    args = parser.parse_args(argv)
    try:
        if args.command == "demo":
            bundle = make_demo(args.output / "bundle", args.seed)
            summary = evaluate(bundle, bundle / "predictions.npz", args.output / "evaluation",
                               seed=args.seed, skip_chemistry=args.skip_chemistry)
            print(f"Synthetic demonstration only: {args.output / 'evaluation' / 'report.html'}")
            print(f"Evaluated {summary['n_test_conditions']} synthetic conditions")
        elif args.command == "import-counts":
            from .ingest import import_counts
            import_counts(args.source, args.metadata, args.output, layer=args.layer, gene_column=args.gene_column)
            print(f"Imported and validated counts bundle: {args.output}")
        elif args.command == "validate":
            bundle = load_bundle(args.bundle)
            print(f"Valid {bundle.manifest['evidence_kind']} bundle: {len(bundle.genes)} genes, "
                  f"{len(bundle.conditions)} conditions, {len(bundle.profiles)} profiles")
        elif args.command == "evaluate":
            evaluate(args.bundle, args.predictions, args.output, bootstrap=args.bootstrap,
                     seed=args.seed, skip_chemistry=args.skip_chemistry,
                     pathway_zero_threshold=args.pathway_zero_threshold)
            print(f"Evaluation report: {args.output / 'report.html'}")
        elif args.command == "preflight":
            from .runtime import preflight
            result = preflight()
            print(json.dumps(result, indent=2))
            return 0 if result["ready"] else 2
        elif args.command == "infer":
            from .inference import infer
            infer(args.bundle, args.model_directory, args.decoder_directory, args.output,
                  model_revision=args.model_revision, decoder_id=args.decoder_id,
                  decoder_revision=args.decoder_revision, assay_compatibility=args.assay_compatibility,
                  seed=args.seed, max_new_tokens=args.max_new_tokens, allow_truncated=args.allow_truncated)
            print(f"BF16 predictions: {args.output}")
        return 0
    except (ValueError, OSError, KeyError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
