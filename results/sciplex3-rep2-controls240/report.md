# CellGemma-StressTest | Study evaluation

Dataset: `sciplex3-rep2-plate-controls240-v1`

## Paired compound-weighted results

| Metric | Model | Mean shift | Model - baseline | Bootstrap 2.5-97.5% (exploratory) | Compounds | Conditions |
| --- | --- | --- | --- | --- | --- | --- |
| pearson_delta | 0.0490 | 0.0430 | 0.0060 | [0.00020241233429910827, 0.011775901665597055] | 2 | 4 |
| rmse_delta | 0.0485 | 0.0474 | 0.0011 | [0.0008394609078870019, 0.001337936942612035] | 2 | 4 |
| pathway_spearman | 0.0332 | 0.0271 | 0.0061 | [0.0018488916176224793, 0.010295109021314502] | 2 | 4 |
| pathway_direction_match | 0.4945 | 0.4958 | -0.0013 | [-0.0052459083975758825, 0.0026178010471204494] | 2 | 4 |
| pathway_rmse | 0.0107 | 0.0103 | 0.0003 | [0.00014810495092888905, 0.0004842730570782574] | 2 | 4 |

Higher correlation/direction match is better; lower RMSE is better.

Small compound sample: the interval describes resampling these observed compounds; it is not evidence of population-level statistical superiority.

## Interpretation limits

- A within-study split does not establish checkpoint-unseen or external generalization.
- Chemical similarity is to evaluation-study TRAIN compounds, not CellGemma's complete training corpus.
- Exposure labels and provenance are user-supplied assertions, not independently certified by this tool.
- Pathway scores are L1-normalized signed weighted response scores; they are not GSEA or calibrated PROGENy activity.
- Response-strength strata use observed test responses and are descriptive, not deployable failure predictions.
- Bootstrap intervals resample compounds conditional on this study; they do not model donor/study generalization.
- Undefined correlations are excluded pairwise and counted; no Normalized Recovery ceiling is estimated.
- Dose comparisons score observed adjacent-dose changes, never universal monotonicity.
- Same two compounds, not additional independent compound validations.
- Arms share rep2 treated cells and nested controls; they are dependent technical sensitivity conditions.
- Original rep1 versus rep2 changes sampling and plate matching together; no isolated causal attribution.
- Dose is confounded with plate assignment; matched controls do not eliminate drug-by-batch interactions.
- One generation per condition; stochastic generation sensitivity remains unresolved.
- Checkpoint exposure unknown; not an independent OOD study.
- Some pathway genes are unmapped; scores are renormalized on mapped weights. Inspect coverage.csv.
- Fewer than 10 test compounds: uncertainty estimates are exploratory and may be unstable.
- Some generations were truncated; these results do not represent complete-generation benchmarks.
- Generated tokens outside the dataset vocabulary were discarded; inspect raw prediction journals.

Full condition/stratum results: report.html and CSV files. Provenance: summary.json.
