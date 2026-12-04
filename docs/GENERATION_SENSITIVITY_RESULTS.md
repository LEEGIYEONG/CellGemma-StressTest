# Generation length and seed sensitivity

The fixed four-condition, three-seed experiment completed all12 trajectories and36 token-prefix predictions. Results are pinned to private Kaggle notebook [CellGemma Generation Sensitivity](https://www.kaggle.com/code/leegiy/cellgemma-generation-sensitivity), **version2**. All five executable code-cell hashes match the submitted retry notebook. The current notebook name differs from the original retry submission; no claim about the cause of the rename/version change is made.

## Main observation

**Every one of the nine seed/budget combinations has higher compound-weighted RMSE than the unchanged mean-shift baseline.** Longer generation did not remove the magnitude-error disadvantage in this fixed pilot. However,4/12 trajectories still lack a recognized stop token at8192tokens, so the question of *fully completed* generation remains unresolved for the entire fixed grid.

| Prefix budget | Mean Pearson r across seeds | Mean model RMSE | Baseline RMSE | Mean RMSE difference | Terminated trajectories /12 |
| --- | --- | --- | --- | --- | --- |
| 2048 | 0.046000 | 0.048721 | 0.047415 | +0.001306 | 6 |
| 4096 | 0.043982 | 0.049005 | 0.047415 | +0.001590 | 8 |
| 8192 | 0.048978 | 0.050252 | 0.047415 | +0.002837 | 8 |

Baseline Pearson r is0.043047. Mean RMSE differences have seed SD0.000125,0.000088 and0.000978 respectively. These describe algorithmic variation across three seeds, not uncertainty across independent biological experiments. See [all nine results](../results/sciplex3-generation-sensitivity/report.md) and [seed variation](../results/sciplex3-generation-sensitivity/seed-variation.csv).

At8192tokens, all three seeds have a positive correlation difference, while all three have worse RMSE and worse pathway-score Spearman than baseline. Metric directions disagree; a small rank/correlation improvement does not establish overall superiority. The mean pathway-Spearman differences at2048/4096/8192 are-0.003765,-0.013934,-0.009001. Pathway scores remain weighted RNA-response summaries, not calibrated pathway activity.

## Termination and output integrity

The following trajectories remained budget-censored at8192:

- UNC0379 0.1uM: seeds42,1729,20261204.
- UNC0379 10uM: seed20261204.

All six Sirtinol trajectories (two doses × three seeds) terminated before4096. The same8/12 trajectories are terminated at4096 and8192; extending to8192 added no newly terminated trajectory.

Summed conflicting-sign gene counts across the12 trajectories increase from31 at2048 to125 at4096 and428 at8192. These are gene-with-conflict counts summed over trajectories, not unique genes across the study, error probabilities or independent events. Raw tokens and conflict identities remain inspectable. The fixed `official-last` decoding rule is retained for every prefix; longer prefixes recompute all rank/count features. Increasing output length can change earlier genes' decoded magnitudes as well as add genes. No condition or seed is excluded for poor accuracy, repetition or censoring.

## Code and log audit

- The original scientific plan, input hashes, prior, model/decoder revision and inference module are unchanged. Seeds42,1729,20261204 are reset before each condition; budgets share a single trajectory within a seed/condition.
- Runtime records confirm Torch2.11.0+cu130, Transformers5.25.1, and7,730,531,328 BF16 parameters on GPUs with no CPU/disk parameter offload. This is empirical T4 BF16 execution, not native T4 BF16 capability.
- The first attempt stopped at the upload helper's1200-second execution limit. Its completed seed42/UNC0379 10uM trajectory is token-for-token identical to the overlapping successful trajectory. It is a reproduction diagnostic, not an additional sample in the grid.
- The repaired wrapper used the intended exact installation pins and an explicit9600-second execution limit. Logs show the final trajectory completed around5556seconds, followed by evaluation and notebook conversion around5630seconds. No7200-second between-trajectory resource stop was reached.
- API `last_run_time` dates remain inconsistent with the client date and are retained verbatim, not used to establish chronology or biological independence.

The audit also identifies two limits in the runner: a predefined resource stop returns normally and therefore could show platform success for an incomplete grid; and EOS/turn termination alone does not imply biological validity. This run's `completion.json`, trajectory identities and all36 prefixes are checked separately from its platform status.

Independent CPU verification decoded all12 token streams identically, reconstructed all36 prefixes with maximum absolute error6.26e-7 (tolerance1e-6), and reproduced aggregate metrics within1.67e-16 (tolerance1e-10). Tokenizer serialization and decoder hashes match; every historical published artifact still matches its frozen hash. The full trace and checks are preserved in [the result archive](../results/sciplex3-generation-sensitivity/README.md).

## Interpretation and remaining work

This is computational sensitivity of a fixed two-compound pilot, not independent OOD validation or evidence about toxicity, mechanism or clinical benefit. Prefixes are coupled within a trajectory; seeds are not additional treated wells. The original population-mean prompt, assay/decoder approximations, plate/dose confounding and unknown checkpoint exposure remain.

The defensible conclusion is: **the measured RMSE disadvantage persists through the tested8192-token budget and three seeds, but complete-generation performance remains unestablished for4/12 trajectories.** Any extension must be a separately specified study with context/resource checks and all missing/censored cases retained. It should not silently replace this fixed-budget result or select favorable outputs.
