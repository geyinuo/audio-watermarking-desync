# 结果汇总 CSV（GitHub 可查看版）

这些是本地 `results/` 下关键汇总结果的副本，放在这里是为了让 GitHub 上也能点开、核对。原始逐条文件（`case_*.mat`、PEAQ 日志、音频、完整 manifest）较大，保留在本地 `results/`、`data/`，未入库（`.gitignore`）。

整理日期：2026-12-20。所有 BER 都是 0–1 比例，乘 100 为百分比；ODG 是 McGill PQevalAudio 的原始输出。

## R1：固定频段 / 搜索 / oracle

| 文件 | 来源 | 说明 |
|---|---|---|
| `fixed_search_20261220/fixed_search.csv` | results/ | FMA-medium 10 秒、4 种解释、默认 MATLAB 攻击，fixed vs search BER |
| `oracle_formula_20261220/oracle_formula.csv` | results/ | 同上，多一列 oracle（真实缩放因子） |
| `oracle_holdout_512_20261220/oracle_conditions.csv` | results/ | holdout，512 锁，N_literal/N_zero_bit0 |
| `oracle_other_512_20261220/oracle_conditions.csv` | results/ | existing/N_nearest，512 锁 |

## R2：搜索先验 λ（|log L|）

| 文件 | 说明 |
|---|---|
| `search_prior_20261220/prior_sweep.csv` | native_formula 默认攻击，λ 扫描 |
| `search_prior_dev_20261220/prior_conditions.csv` | dev 条件批，λ 扫描 |
| `search_prior_holdout_20261220/prior_conditions.csv` | holdout 条件批，λ 扫描 |
| `conditions_other_profiles_20261220/prior_conditions.csv` | existing/N_nearest 512 锁，λ 扫描 |

## R3：时长感知对齐与长音频

| 文件 | 说明 |
|---|---|
| `align_dev_20261220/alignment_conditions.csv`、`align_holdout_20261220/alignment_conditions.csv`、`align_other_profiles_20261220/alignment_conditions.csv` | TSM 对齐前后 BER |
| `align_metadata_20261220/metadata_check.csv` | 原长度估计偏差 × 对齐 BER |
| `blind_alignment_holdout_20261220/blind_alignment_summary.csv` | 盲选长度比例的结果 |
| `aligned_fixed_holdout_20261220/aligned_fixed.csv`、`aligned_fixed_other_20261220/aligned_fixed.csv` | 对齐后再固定频段 |
| `align_prior_dev_20261220/align_prior.csv`、`align_prior_holdout_20261220/align_prior.csv`、`align_prior_other_20261220/align_prior.csv` | 对齐 + 搜索先验 |
| `native_durations_20261219/alignment_tsm.csv` | 实验 A：10/30/60/120 秒对齐 |
| `durations_existing_20261220/decoded.csv` | existing 的 10/30/60/120 秒（512 锁） |

## 公式定义核查（阶段二）

| 文件 | 说明 |
|---|---|
| `formula_matrix_20261219.csv` | 24 种解释组合、1728 条 |
| `formula_matlab_parity_20261219/result.json` | Python/MATLAB 数值对照 |
| `native_formula_20261219/trials.csv`、`quality.json` | 默认攻击 + ODG |
| `native_conditions_20261219/trials.csv`、`native_conditions_holdout_20261219/trials.csv`、`tone_checks.json` | 攻击条件与纯音核验 |
| `native_durations_20261219/trials.csv`、`quality.json`、`embeds.json` | 时长实验 A 的 BER/ODG/嵌入信息 |

## 常见攻击、裁剪、噪声

| 文件 | 说明 |
|---|---|
| `formula_common_durations_20261219.csv` | 24 片段 × 3 种解释 × 14 种常见攻击 |
| `crop_fma_20261219.csv` | 裁剪恢复结果 |
| `robust_fma_noise_20261219.csv` | 强噪声补偿对照 |

## 说明

- 这些是**副本**，不是重新生成的结果；生成脚本在 `experiments/`，入口见 `docs/native_optimization_20261220.md` 的「相关脚本」。
- 搭档负责的 R4–R7 汇总结果在 `docs/partner_20261220/`（以及 `docs/r5_local.csv` 等），已单独入库。
- 完整数据与原始结果（音频、case 文件、每条 PEAQ 日志）在本地 `data/`、`results/`，不在 GitHub。
