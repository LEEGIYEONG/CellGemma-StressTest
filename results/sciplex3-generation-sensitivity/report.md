# Generation length and seed sensitivity

| Budget | Seed | Pearson r: model / baseline | RMSE: model / baseline | Terminated /4 |
| --- | --- | --- | --- | --- |
| 2048 | 42 | 0.047095 / 0.043047 | 0.048864 / 0.047415 | 1 |
| 2048 | 1729 | 0.044655 / 0.043047 | 0.048666 / 0.047415 | 3 |
| 2048 | 20261204 | 0.046249 / 0.043047 | 0.048632 / 0.047415 | 2 |
| 4096 | 42 | 0.044588 / 0.043047 | 0.049103 / 0.047415 | 3 |
| 4096 | 1729 | 0.045963 / 0.043047 | 0.048978 / 0.047415 | 3 |
| 4096 | 20261204 | 0.041396 / 0.043047 | 0.048934 / 0.047415 | 2 |
| 8192 | 42 | 0.052623 / 0.043047 | 0.049428 / 0.047415 | 3 |
| 8192 | 1729 | 0.046441 / 0.043047 | 0.049996 / 0.047415 | 3 |
| 8192 | 20261204 | 0.047872 / 0.043047 | 0.051332 / 0.047415 | 2 |

Seed variation is computational, not biological replication. Prefix budgets share trajectories. All conditions and seeds are retained.
Stopped output is not evidence of biological correctness. If any longest-budget trajectory is censored, complete-generation conclusions remain unresolved.
Metric directions may disagree. No statistical superiority, independent OOD, mechanistic or clinical claim is established.
