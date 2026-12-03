# DMS-20 full results (2026-10-24)

All separately approved DMS-20 baseline, candidate, and optimization rows are
listed below. The quality gate is canonical macro accuracy ≥ 0.75 and every
category accuracy ≥ 0.40. “Gate” reflects both conditions, not speed.
Per-decision timing is mean latency in milliseconds.

| Row | Canonical macro accuracy | Mean ms / decision | Failed outputs | Quality gate |
|---|---:|---:|---:|:---:|
| Julia-1 CPU | 0.52308 | 19.825 | 0 | No |
| Kev-4B CPU | 0.80039 | 7,867.530 | 0 | Yes |
| Lev CPU | 0.78723 | 9,330.000 | 0 | Yes |
| Strands Decider 2B CPU | 0.73712 | 627.186 | 13 | No |
| Tev1-0.8B MPS | 0.62646 | 354.033 | 0 | No |
| Tev1-4B MPS | 0.78189 | 944.499 | 0 | Yes |
| Bespoke Nimble-9B MPS | 0.79401 | 1,863.194 | 0 | Yes |
| Qwen3.5-0.8B-decision MLX 8-bit | 0.52459 | 367.922 | 0 | No |
| D1A E2B MLX 8-bit | 0.59734 | 75.714 | 18 | No |
| Kev-4B MPS BF16 / SDPA | 0.79737 | 685.509 | 0 | Yes |
| Lev MPS BF16 | 0.78600 | 1,721.729 | 0 | Yes |
| Strands Decider 2B MPS BF16 | 0.74018 | 240.927 | 16 | No |
| Tev1-0.8B MPS batch 4 | 0.62769 | 302.462 | 0 | No |
| Tev1-4B MPS batch 4 | 0.78095 | 1,053.200 | 0 | Yes |
| Nimble-9B MPS batch 4 | 0.78805 | 1,949.674 | 0 | Yes |
| Nimble-9B MPS linear attention | 0.00000 | 1,448.927 | 1,368 | No |
| Qwen3.5-0.8B-decision MLX 4-bit | 0.52829 | 247.915 | 0 | No |
| D1A E2B MLX 4-bit | 0.59586 | 73.816 | 13 | No |
| Jev-Style-2B-Decision-v3 MLX BF16 | 0.75202 | 130.312 | 0 | Yes |
| Jev-Style-2B-Decision-v3 MLX 8-bit | 0.75105 | 121.561 | 0 | Yes |
| Jev-Style-0.8B-Decision-v3 MLX 8-bit | 0.65506 | 56.536 | 0 | No |
| Von 1.2.0 CPU | 0.69263 | 118.428 | 0 | No |

Von was freshly rerun on all frozen DMS-20 inputs in canonical and reversed
option order. It produced 1,368 valid predictions with no choice flips. The
fresh prediction file matches the earlier DMS-20 rescore artifact by digest;
the timing shown here is from the fresh run on the current host.

Nimble linear attention produced non-finite logits and 1,368 invalid outputs.
Strands MPS BF16 produced 16 failed outputs; D1A 8-bit produced 18 failures,
and D1A 4-bit produced 13. The D1A 4-bit row is only 1.026× faster than the
8-bit baseline and its canonical macro accuracy is 0.59586. Qwen 4-bit is
1.484× faster than Qwen 8-bit but remains below the quality threshold.

The Jev-Style 2B BF16 and 8-bit rows both meet the point-estimate quality gate.
Their paired macro-accuracy difference is 0.000975 (BF16 minus 8-bit), with a
95% paired-bootstrap interval of -0.00323 to 0.00493; the benchmark does not
show a reliable quality difference between precisions. The 2B 8-bit row has a
lower mean latency (121.561 ms versus 130.312 ms). Jev-Style 0.8B 8-bit is
faster at 56.536 ms but misses the macro-accuracy threshold at 0.65506.
All three rows returned 1,368 valid predictions with no oversize inputs. Their
raw macro Brier scores / top-label ECE are 0.34786 / 0.06606 (2B BF16),
0.34822 / 0.06799 (2B 8-bit), and 0.45953 / 0.10741 (0.8B 8-bit); no
calibration fitting was applied.

The proposal JSON preserves the pilot-time proposal snapshot referenced by the
Kev receipt; completed variant outcomes are listed here.

Evidence: original DMS-20 run under `dms20-run-2026-10-22/`; candidate follow-up
report `dms20-followup-evaluation-2026-10-23.json`; optimization result addenda
and per-row run receipts in this directory; Von evidence in
`dms20-von-cpu-rerun-matrix-2026-10-25.json`,
`dms20-von-cpu-rerun-receipt-2026-10-25.json`, and
`dms20-von-cpu-rerun-2026-10-25/`; the prior rescore-only Von record remains
under `dms20-von-cpu-run-2026-10-24/`. Jev-Style matrix, measurements,
predictions, and evaluation are under
`dms20-jevstyle-mlx-run-2026-10-24/`. The original matrices and baseline
results remain unchanged.
