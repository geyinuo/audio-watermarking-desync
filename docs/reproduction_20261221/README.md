# Latest reproduction experiments — 2026-12-21

The CSV files in this directory retain the numerical evidence from experiments on saved attack waveforms. BER fields in CSV files are fractions; percentages below multiply by 100. Results from the paper are approximate equal-weight summaries of Table III. Exact original tracks and attack settings were unavailable.

## Desynchronization results

| Attack | Rate | Baseline BER | Receiver extension BER | Paper reference |
|---|---:|---:|---:|---:|
| TSM | 30 bps | 20.23% | 3.85% | 1.94% |
| TSM | 40 bps | 25.27% | 9.92% | 1.99% |
| PSM | 30 bps | 5.01% | 3.02% | 2.65% |
| PSM | 40 bps | 10.72% | 8.24% | 3.22% |

Each row averages 48 records from three music genres, four nested clip durations (10, 30, 60, 120 seconds), and four attack factors. The candidate embedding interpretation uses N mapping, MATLAB endpoints, mean Gamma, and literal quantization. MATLAB attacks use a 512-point window with phase locking. The TSM receiver uses known attack class and embedding parameters, inferred effective length, tail correction, and residual-based Gamma calibration. PSM uses joint frequency/Gamma search and global phase offset at 30 bps, with local frame offset at 40 bps. Neither receiver reads the reference audio, actual attack multiplier, or correct bits. Correct bits are used in scoring.

The separate 10-second other-track group reached 2.375% TSM and 2.646% PSM at 40 bps. It was examined during development, so these are cross-track checks, not an untouched final validation set.

Evidence: [rounded frame boundaries](rounded_frames_20261221/summary.csv), [tail correction](tail_corrected_frames_20261221/summary.csv), [TSM joint receiver](tsm_joint_blind_20261221/summary.csv), [PSM global receiver](psm_blind_20261221/summary.csv), [PSM local receiver](psm_local_compensation_20261221/summary.csv).

## Mechanism diagnostics

- [Residual grid and summary](residual_diagnosis_20261221/summary.csv), [candidate curves](residual_diagnosis_20261221/curves.csv), [frame errors](residual_diagnosis_20261221/frames.csv).
- [Gamma and alignment diagnosis](receiver_distortion_holdout_20261221/summary.csv), [frame features](receiver_distortion_holdout_20261221/frames.csv).
- [Low/mid scaling ratios](feature_ratio_condition_20261221/cases.csv), [per-frame features](feature_ratio_condition_20261221/frames.csv), [PSM block feature diagnosis](psm_local_diagnostic_20261221/blocks.csv).

Nominal-factor, original-Gamma, and oracle-ratio columns are reference-assisted diagnostic values; they must not be reported as blind receiver results.

## Joint quality and robustness

The six weighted embedding strengths were evaluated on the same six 10-second music excerpts (three per rate). SNR and ODG are computed on the same marked waveforms used for AWGN/TSM/PSM. ODG uses PQevalAudio; attack rates and receivers are as above with AWGN receiver compensation. At 40 bps, k=0.18 gives SNR 29.04 dB, ODG -2.267, AWGN15 BER 0.50%, TSM BER 6.50%, and PSM BER 6.625%. At k=0.06, the ODG improves to -0.983 but AWGN15/TSM/PSM errors reach 26.67%/20.21%/20.48%. This screening experiment does not establish a configuration simultaneously matching the paper's audio quality and robustness.

Evidence: [six-strength summary](joint_latest_receiver_20261221/latest_summary.csv), [per-embedding joint results](joint_latest_receiver_20261221/latest_joint_metrics.csv), [individual native attack BER](joint_latest_receiver_20261221/latest_attack_ber.csv), [new strength AWGN records](joint_latest_receiver_20261221/noise.csv).

Experiment implementations are in `experiments/compare_rounded_frames.py`, `compare_tail_corrected_frames.py`, `compare_tsm_joint_blind.py`, `compare_psm_blind.py`, `compare_psm_local_compensation.py`, `diagnose_receiver_distortion.py`, `measure_feature_scaling.py`, `joint_quality_noise.py`, and `collect_latest_joint_quality.py`. Native MATLAB attack waveforms, source music, and local run environments are not part of this data snapshot.
