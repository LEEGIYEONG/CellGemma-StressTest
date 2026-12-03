# Control and source-replicate sensitivity

| Protocol | Gene-change r: model / mean shift | r difference | RMSE: model / mean shift | Capped /4 |
| --- | --- | --- | --- | --- |
| rep1 pooled controls30 | 0.672129 / 0.676836 | -0.004707 | 0.045423 / 0.045108 | 0 |
| rep2 plate controls30 | 0.096601 / 0.086602 | +0.009999 | 0.058551 / 0.057800 | 2 |
| rep2 plate controls240 | 0.049037 / 0.043047 | +0.005989 | 0.048504 / 0.047415 | 2 |

## Limits

- Two compounds only; do not claim population-level superiority or independent OOD.
- Rep2 arms have identical treated profiles and nested controls; they are dependent sensitivity conditions.
- Rep1-to-rep2 differences combine replicate, plate matching and treated-cell sampling changes.
- One stochastic generation per condition; generation variability is unresolved.
- Capped outputs are fixed-budget predictions, not verified complete response sequences.
