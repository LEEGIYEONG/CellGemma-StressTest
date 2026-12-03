# Rep2 plate-matched controls240

Pinned Kaggle version4; all executable source cells match the submitted notebook. Four actual BF16 predictions, 18,205 genes, two test compounds. Rep1 training profiles and the prior remain unchanged. Rep2 treated samples90 cells/condition; controls240 cells/plate; balanced k10, depth1063 and log1p. Model inputs are population-mean controls, a pilot approximation.

**Capped predictions: 2/4** under the frozen2,048-token budget. Scores describe that budgeted predictor, not a complete-generation benchmark. One generation per condition leaves sampling variability unresolved. These are dependent control-sensitivity arms, not additional independent biological replicates or independent OOD validation.

The data are a transformed public SciPlex3 subset under the applicable upstream **CC BY4.0** terms, with HGNC and WikiPathways CC0 resources. See [full attribution](../sciplex3-pilot-v1/ATTRIBUTION.md). Additional changes: fixed hash sampling from A549 rep2/24h, plate-matched nested vehicle controls, nine treated microbulks/condition, and unchanged frozen rep1 training inputs. No model weights, credentials or full original dataset are included.

See [the frozen protocol](../../docs/REPLICATE_ROBUSTNESS_PROTOCOL.md). Reproduce scoring without GPU/LLM weights:

```bash
python scripts/verify_published_pilot.py --source results/sciplex3-rep2-controls240 --output runs/check-rep2-controls240
```

The two arms share all treated profiles and nested controls. Their scores must not be pooled as eight independent compound validations. Input/source integrity and CPU reconstruction checks are preserved with the results.
