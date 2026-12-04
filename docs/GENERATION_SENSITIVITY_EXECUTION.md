# Execution amendments: generation sensitivity v1

The scientific grid and original plan remain frozen. This record distinguishes operational repairs from changes to experimental conditions.

## Attempt1: execution timeout

Kaggle script version377727344 (notebook v1) stopped at1212.1seconds with an execution-time-limit message and exit137. The upload helper passed `timeout=1200`; the installed Kaggle SDK documents that argument as the **maximum notebook run time**, not an HTTP request timeout. This was insufficient for the long-output experiment.

The first trajectory, seed42 / UNC0379 10uM, completed at3003tokens. The next trajectory had started. Partial outputs and logs are retained; this incomplete attempt cannot answer the full-grid question. Its completed case is not pooled into the final grid or selected by prediction quality.

The submitted installer also retained package version ranges due to an overly broad cell selector. The numerical runtime guard enforced exact Torch2.11.0+cu130 and Transformers5.25.1 before model loading; generation passed that guard. The builder now selects the installation cell explicitly and checks the resulting pin.

## Attempt2: identical scientific grid, repaired execution wrapper

Before any attempt2 output is inspected, allow one full-grid retry with a9,600-second execution limit, subject to remaining GPU quota. Retain all conditions, seeds, token budgets, source inference module, generation settings, input hashes, decoder and7200-second between-trajectory resource rule. Apply the intended exact installation pins. This is a complete retry, not outcome-based selection of individual cases or seeds.

Attempt1 remains an operational failure record. Attempt2 supplies the primary grid only if all12 trajectories and36 prefixes complete and pass independent verification. Compare the overlapping first trajectory across attempts as a reproducibility diagnostic, without assuming cross-session bitwise determinism. If attempt2 remains incomplete or censored at8192, report that limitation; do not claim complete-generation sensitivity was resolved.

The frozen plan's inference-source hashes stay unchanged. Wrapper/install changes and both notebook source hashes are recorded separately. No paid compute or automatic precision fallback is introduced.
