# First measured SciPlex3 pilot (protocol v1)

Execution output is pinned to **Kaggle version4**. The first submission receipt was v1; all seven executable source cells match. Two compounds, four conditions, one biological replicate, unknown checkpoint exposure. CellGemma Pearson change r0.6721 versus train-only mean-shift0.6768: no aggregate advantage in this pilot.

See [the full results](../../docs/MEASURED_PILOT_RESULTS.md), [protocol](../../docs/MEASURED_PILOT.md) and [data attribution](ATTRIBUTION.md). The 382 pathway membership scores are not GSEA or calibrated activity estimates. Bootstrap ranges are exploratory with n=2.

`study-bundle.zip` contains the six-file processed measured study, including the original train partition. `predictions.npz` and its sidecar contain saved real BF16 predictions. The response journal, generation and device records, verification and reports preserve supporting evidence. No model weights, API credentials, raw full dataset or private notebook account credentials are distributed.

After installing the package, reproduce scoring on CPU without downloading the LLM:

```bash
python scripts/verify_published_pilot.py --output runs/published-pilot-check
```

Original source-file checksum was not fully verified at initial pilot execution; selected byte ranges and mapping files were hash-audited. Any later whole-source verification is supplementary and does not alter this fixed bundle.

## Later whole-source validation

The complete original source now matches its published MD5. All 701 originally used byte ranges match that verified full source. See full-source-supplement.json. This supplementary check changes neither the study bundle nor the saved predictions.
