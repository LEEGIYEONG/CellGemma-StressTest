# CellGemma-StressTest | Study evaluation

Dataset: `sciplex3-A549-rep1-budgeted-pilot-v1`

## Paired compound-weighted results

| Metric | Model | Mean shift | Model - baseline | Bootstrap 2.5-97.5% (exploratory) | Compounds | Conditions |
| --- | --- | --- | --- | --- | --- | --- |
| pearson_delta | 0.6721 | 0.6768 | -0.0047 | [-0.008644134503874579, -0.0007704100584975393] | 2 | 4 |
| rmse_delta | 0.0454 | 0.0451 | 0.0003 | [5.3357469317290296e-05, 0.0005770378963949677] | 2 | 4 |
| pathway_spearman | 0.5718 | 0.5831 | -0.0113 | [-0.0158441519021022, -0.006829607797528503] | 2 | 4 |
| pathway_direction_match | 0.6931 | 0.6931 | 0.0000 | [-0.002617801047120394, 0.002617801047120505] | 2 | 4 |
| pathway_rmse | 0.0094 | 0.0093 | 0.0001 | [6.648210362738757e-05, 0.00012014210120212324] | 2 | 4 |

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
- Only two test compounds and one biological replicate; compound bootstrap is descriptive.
- Control population pooled within A549 rep1; plate effects are not isolated.
- Thirty source-order cells per condition; sensitivity to sampling and generation not yet measured.
- Exact paper HGNC vocabulary and balanced clustering details may differ; no response-strength filtering or OT pairing.
- Fixed 2048-token output budget; capped generations evaluated as a budgeted predictor, not full EOS generations.
- Some pathway genes are unmapped; scores are renormalized on mapped weights. Inspect coverage.csv.
- Fewer than 10 test compounds: uncertainty estimates are exploratory and may be unstable.
- Generated tokens outside the dataset vocabulary were discarded; inspect raw prediction journals.

Full condition/stratum results: report.html and CSV files. Provenance: summary.json.
