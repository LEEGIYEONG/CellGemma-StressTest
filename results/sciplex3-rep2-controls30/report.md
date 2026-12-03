# CellGemma-StressTest | Study evaluation

Dataset: `sciplex3-rep2-plate-controls30-v1`

## Paired compound-weighted results

| Metric | Model | Mean shift | Model - baseline | Bootstrap 2.5-97.5% (exploratory) | Compounds | Conditions |
| --- | --- | --- | --- | --- | --- | --- |
| pearson_delta | 0.0966 | 0.0866 | 0.0100 | [0.003775241532479004, 0.016223199711355885] | 2 | 4 |
| rmse_delta | 0.0586 | 0.0578 | 0.0008 | [0.000288643072392486, 0.0012132249160830763] | 2 | 4 |
| pathway_spearman | 0.0493 | 0.0455 | 0.0038 | [-0.01230212032143611, 0.019863556383982628] | 2 | 4 |
| pathway_direction_match | 0.4764 | 0.4771 | -0.0007 | [-0.006544502617800929, 0.005235602094240843] | 2 | 4 |
| pathway_rmse | 0.0134 | 0.0133 | 0.0001 | [-6.341044946324599e-05, 0.0002644106522003663] | 2 | 4 |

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
