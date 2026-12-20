# 本轮优化结果（2026-12-20）：搜索对照、搜索先验、对齐验证

本文记录 geyinuo 负责的 R1/R2/R3。所有结果都以「候选公式解释 + 接收端」为对象；论文原方法只有搜索（`lambda=0`），其余为扩展。数据：`results/native_formula_20261219`（FMA-medium 12 首 10 秒，k=0.23，seed=701，MATLAB 默认 TSM/PSM，4 倍率）；条件批次为 `results/native_conditions_20261219`（dev 6 首）与 `results/native_conditions_holdout_20261219`（独立 6 首）。BER 为百分比，每格 4 倍率均值；`normalized=True`。

## R1：固定频段 vs 残差搜索 vs 已知正确缩放因子（诊断）

同一批 384 条 case（4 种公式解释 × 2 速率 × 2 攻击 × 4 倍率）。`fixed` 是 L=1；`search` 是原文最小残差搜索；`oracle` 用攻击真实使用的 L（TSM 为 1，PSM 为攻击倍率）——仅诊断，不是盲方法。

| 配置 / bps | 攻击 | fixed | search | oracle |
|---|---:|---:|---:|---:|
| N_literal / 30 | TSM | 22.76 | 30.37 | 22.76 |
| N_literal / 30 | PSM | 31.42 | 27.62 | 18.65 |
| N_literal / 40 | TSM | 32.43 | 39.18 | 32.43 |
| N_literal / 40 | PSM | 39.65 | 37.31 | 31.48 |
| N_nearest / 30 | TSM | 21.62 | 23.62 | 21.62 |
| N_nearest / 30 | PSM | 29.86 | 19.76 | 17.08 |
| N_nearest / 40 | TSM | 31.03 | 37.86 | 31.03 |
| N_nearest / 40 | PSM | 38.15 | 38.20 | 30.35 |
| N_zero_bit0 / 30 | TSM | 22.25 | 22.81 | 22.25 |
| N_zero_bit0 / 30 | PSM | 30.47 | 18.85 | 17.83 |
| N_zero_bit0 / 40 | TSM | 31.40 | 36.22 | 31.40 |
| N_zero_bit0 / 40 | PSM | 38.52 | 38.56 | 31.03 |
| existing / 30 | TSM | 13.22 | 13.31 | 13.22 |
| existing / 30 | PSM | 27.85 | 8.72 | 8.47 |
| existing / 40 | TSM | 17.26 | 23.75 | 17.26 |
| existing / 40 | PSM | 37.78 | 23.75 | 16.41 |

**结论**

- **TSM 下搜索经常比固定频段差**（8 个 profile×bps 组合里 fixed 都不高于 search）；TSM 不改变音高，真实 L=1，搜索容易被相邻候选带偏。
- **PSM 下搜索多数更好**（`existing` 最明显；N_literal/N_zero_bit0 改善较小）。
- **oracle 仍到不了论文目标**：PSM 即使已知正确 L，N_literal/N_zero_bit0 的 BER 仍有 17–31%；说明剩余差距不仅是搜索定位，攻击协议/数据/定义同样有影响。
- `normalized=True` 明显优于 `False`（例如 existing/30 PSM：8.72 vs 20.86），保留正文 Eq.(21) 的归一化。
- **交叉验证**：用搭档实现的 `experiments/fixed_search.py` 在同一数据上重跑，384 对 fixed/search 结果与本节完全一致（最大差 0）。

文件：[oracle_formula.csv](results_summary/oracle_formula_20261220/oracle_formula.csv)、[fixed_search.csv](results_summary/fixed_search_20261220/fixed_search.csv)。

## R2：搜索先验 λ（惩罚 |log L|）

在残差上加 `λ·|log L|`（残差按比特平均），λ=0 即原搜索，λ 越大越接近固定 L=1。

| 数据 | λ=0 | λ=0.01 | λ=0.02 | λ=0.05 | λ=0.10 | λ=0.20 |
|---|---:|---:|---:|---:|---:|---:|
| dev 默认攻击 | 27.49 | 26.32 | 25.82 | **25.34** | 26.41 | 28.23 |
| dev 条件批 | 16.47 | 16.00 | **15.75** | 16.21 | 17.17 | 19.28 |
| holdout 条件批 | 18.55 | 17.84 | 17.70 | **17.56** | 18.40 | 20.81 |

**结论**：小幅先验在 dev 与独立 holdout 上都降低了总 BER（dev 条件批最好 λ≈0.02，holdout 最好 λ≈0.05；差距很小）。TSM 的收益明显、PSM 基本持平或略差。**属于小幅改进（约 0.3–2.2 个百分点），不是突破**；大 λ 会显著伤害 PSM。

文件：[prior_sweep.csv](results_summary/search_prior_20261220/prior_sweep.csv)、[dev 条件批](results_summary/search_prior_dev_20261220/prior_conditions.csv)、[holdout 条件批](results_summary/search_prior_holdout_20261220/prior_conditions.csv)。

## R3：时长感知对齐的独立验证

TSM 下把收到音频重采样回原采样网格并修正有效采样率（需要 `original_samples`），其余不变。50% 重叠的窗条件（512 点锁定）下收益最大。

| 条件 | dev：baseline → aligned | holdout：baseline → aligned |
|---|---:|---:|
| fft512_lock0 | 27.21 → 24.63 | 29.78 → 27.87 |
| fft256_lock0 | 24.35 → 23.81 | 26.97 → 25.64 |
| fft512_lock1 | 8.24 → 4.70 | 12.31 → 7.38 |
| fft1024_lock1 | 10.55 → 8.44 | 11.44 → 8.88 |

**结论**：独立 holdout 上对齐同样降低了 TSM BER（512 锁 12.31→7.38，1024 锁 11.44→8.88），与实验 A 的长音频结果一致（120 秒 512 锁：N_literal/40 39.50→9.89 等）。这是**依赖原长度的扩展**。

**元数据敏感性**（holdout 512 锁 TSM，n=48）：假设原长度比例 0.90/0.95/0.98/1.00/1.02/1.05/1.10 时，BER 为 7.00/8.87/9.57/7.38/9.19/8.89/9.32——**不单调**，真实值不是严格最优，但 ±10% 内对齐都还有收益。**盲估计试验**（用残差最小来选长度比例）只有 0/48 选对真实倍率，平均 BER 7.07 只是与对齐接近而非找到了正确尺度；因此**不能声称不需要元数据**。

文件：[dev 对齐](results_summary/align_dev_20261220/alignment_conditions.csv)、[holdout 对齐](results_summary/align_holdout_20261220/alignment_conditions.csv)、[元数据检查](results_summary/align_metadata_20261220/metadata_check.csv)、[盲对齐](results_summary/blind_alignment_holdout_20261220/blind_alignment_summary.csv)、[实验 A 时长](results_summary/native_durations_20261219/alignment_tsm.csv)。

## 补充：existing / N_nearest 在 512 锁下的结果（鲁棒性与音质的取舍）

为检验「2N 映射 + nearest 量化」（`existing`）与 N 映射的差别，新跑了一批 `results/conditions_other_profiles_20261220`：FMA-medium 全部 12 首 10 秒、`existing` 与 `N_nearest`、512 点锁定、TSM/PSM × 4 倍率 = 192 条（seed 701，λ=0 原搜索）。下表是 holdout（每体裁第二首的 6 首）的结果，BER % 为 TSM / PSM：

| 配置 | 30 bps | 40 bps | ODG 30 / 40 |
|---|---:|---:|---:|
| existing（2N/nearest） | 5.89 / 2.19 | **2.00 / 1.35** | −3.008 / −1.176 |
| N_nearest | 12.86 / 9.25 | 11.19 / 4.06 | −1.088 / −0.208 |
| N_literal | 13.47 / 8.61 | 11.17 / 5.31 | −1.662 / −0.404 |
| N_zero_bit0 | 13.28 / 8.67 | 11.33 / 4.90 | −1.303 / −0.307 |

- **existing 的 BER 明显最好**：holdout 40 bps 的 TSM/PSM 2.00/1.35，与论文 1.99/3.22 相比接近或更低；30 bps 为 5.89/2.19。
- 再加对齐（TSM，需原长度）：holdout existing 30 bps TSM 5.89→1.92、40 bps 2.00→0.73。
- **但 ODG 反过来**：existing 的 ODG 比 N_literal/N_zero 更差（30 bps −3.0，40 bps −1.18）；N_literal/N_zero 的 40 bps ODG 在 −0.4 ~ −0.3（好于论文 −0.81），但 BER 高得多。论文要求的「音质 −0.75/−0.81 + BER 1.9–3.2%」**没有一套配置能同时满足**。
- 这说明：**公式解释（2N vs N、量化分支）是「鲁棒性 vs 音质」的核心权衡**；现有数据无法确定作者用的是哪一套。

数据：[other profiles](results_summary/conditions_other_profiles_20261220/prior_conditions.csv)、[other profiles 对齐](results_summary/align_other_profiles_20261220/alignment_conditions.csv)。

![解释的鲁棒性-音质取舍](profile_tradeoff_20261220.png)

## 512 锁下的 oracle 诊断（holdout）

同一批 holdout（6 首，512 点锁定）上的 fixed / search / oracle（真实 L；TSM 为 1，PSM 为攻击倍率）——BER %：

| 配置 / bps | 攻击 | fixed | search | oracle |
|---|---|---:|---:|---:|
| existing / 30 | TSM | 5.75 | 5.89 | 5.75 |
| existing / 30 | PSM | 24.64 | 2.19 | 2.19 |
| existing / 40 | TSM | 2.00 | 2.00 | 2.00 |
| existing / 40 | PSM | 26.35 | 1.35 | 1.40 |
| N_nearest / 30 | TSM | 12.19 | 12.86 | 12.19 |
| N_nearest / 30 | PSM | 25.47 | 9.25 | 8.39 |
| N_nearest / 40 | TSM | 7.92 | 11.19 | 7.92 |
| N_nearest / 40 | PSM | 23.10 | 4.06 | 4.42 |
| N_literal / 30 | TSM | 12.67 | 13.47 | 12.67 |
| N_literal / 30 | PSM | 25.50 | 8.61 | 7.81 |
| N_literal / 40 | TSM | 8.44 | 11.17 | 8.44 |
| N_literal / 40 | PSM | 25.19 | 5.31 | 4.98 |
| N_zero_bit0 / 30 | TSM | 12.75 | 13.28 | 12.75 |
| N_zero_bit0 / 30 | PSM | 25.75 | 8.67 | 7.89 |
| N_zero_bit0 / 40 | TSM | 8.06 | 11.33 | 8.06 |
| N_zero_bit0 / 40 | PSM | 23.98 | 4.90 | 4.83 |

**结论**

- TSM：oracle 与 fixed 相同（真实 L = 1），且普遍低于 search —— 512 锁下 TSM 的搜索仍在挑错 L；对齐可以把它拉回到 fixed 附近（见 R3）。
- PSM：search 已非常接近 oracle（差距 0–1.2 个百分点），说明 512 锁下频率定位已不是主要瓶颈；oracle 偶尔略差于 search（名义真实倍率并非严格最优）。
- 因此 N_literal/N_zero 的剩余 BER 差距（40 bps PSM 约 5% vs 论文 3.2%）不能主要归因于搜索定位；更可能是攻击协议/数据/定义。existing 在 BER 上更接近甚至优于论文，但音质更差。

数据：[oracle holdout](results_summary/oracle_holdout_512_20261220/oracle_conditions.csv)、[oracle other](results_summary/oracle_other_512_20261220/oracle_conditions.csv)。

## 对齐后再固定频段（TSM，holdout 512 锁）

TSM 保音高，真实 L=1；对齐后可以直接用固定频段解码（search=False）。holdout 512 锁 TSM，BER %：

| 配置 / bps | 基线 search | 对齐+search | 对齐+fixed |
|---|---:|---:|---:|
| existing / 30 | 5.89 | 1.92 | 2.00 |
| existing / 40 | 2.00 | 0.73 | 0.77 |
| N_nearest / 30 | 12.86 | 8.28 | 8.22 |
| N_nearest / 40 | 11.19 | 4.27 | 5.31 |
| N_literal / 30 | 13.47 | 8.56 | 8.33 |
| N_literal / 40 | 11.17 | 8.40 | 5.42 |
| N_zero_bit0 / 30 | 13.28 | 8.08 | 8.25 |
| N_zero_bit0 / 40 | 11.33 | 4.50 | 5.31 |

**结论**：对齐+fixed 不是统一更好：N_literal 40 改善明显（8.40→5.42），N_literal 30、N_nearest 30 小幅改善；existing、N_zero 40、N_nearest 40 略差。对齐后 search 已接近名义真值，搜索仍可能利用攻击窗/相位效应找到比 L=1 更好的候选；因此不能简单把 TSM 解码改成 fixed。报告里两种都列。

数据：[aligned fixed holdout](results_summary/aligned_fixed_holdout_20261220/aligned_fixed.csv)、[aligned fixed other](results_summary/aligned_fixed_other_20261220/aligned_fixed.csv)。

## 时长泛化（existing 2N/nearest，512 锁）

在 `data/fma_durations` 的 24 个片段（6 首完整录音的 10/30/60/120 秒嵌套截段，每体裁第一首）上，用 existing 解释、512 锁、seed=701，共 192 条攻击/解码（BER %，每格 3 首 × 4 倍率均值）。注意：这与 holdout 六首不是同一段音频，数值不能直接比较。

| bps | 攻击 | 10s | 30s | 60s | 120s |
|---|---:|---:|---:|---:|---:|
| 30 | TSM 基线 → 对齐 | 4.28 → 1.53 | 12.60 → 3.77 | 23.59 → 3.22 | 33.04 → 2.56 |
| 30 | PSM 基线（对齐为恒等） | 1.64 | 2.44 | 2.55 | 2.34 |
| 40 | TSM 基线 → 对齐 | 4.75 → 3.67 | 21.14 → 7.49 | 37.58 → 8.51 | 42.54 → 7.04 |
| 40 | PSM 基线 | 9.31 | 5.63 | 7.44 | 6.67 |

**结论**：existing 的 TSM 基线同样随长度严重恶化（30 bps 4.28→33.04；40 bps 4.75→42.54），对齐把它拉回到 1.5–8.5%；PSM 在各时长保持稳定（1.6–9.3%）。30 bps 对齐后接近或优于论文目标（1.94/2.65），40 bps 仍高于论文（1.99/3.22），尤其 PSM 约 5.6–9.3%。

数据：[decoded.csv](results_summary/durations_existing_20261220/decoded.csv)。

## 建议的接收端组合（扩展）

- TSM：对齐（需 `original_samples`）后搜索，可加先验 λ=0.02；
- PSM：搜索，可加先验 λ=0.02；
- 若以 BER 为优先，现有最好的解释是 `existing`（2N/nearest）：holdout 512 锁下 40 bps TSM/PSM = 2.00/1.35，加对齐后 TSM 0.73；若以 ODG 为优先，则 `N_literal`/`N_zero_bit0` 更好（40 bps holdout ODG −0.40/−0.31），但 BER 高得多。**目前没有一套同时满足两者的配置。**
- 复现基线始终保留为“无先验、无对齐”的原搜索，报告里分开列。

组合效果（holdout，`fft512_lock1`；TSM = 对齐 + 先验 0.02，PSM = 先验 0.02；BER %）：

| 配置 / bps | TSM 基线 → 组合 | PSM 基线 → 组合 |
|---|---:|---:|
| N_literal / 30 | 13.47 → 8.56 | 8.61 → 8.33 |
| N_literal / 40 | 11.17 → 4.77 | 5.31 → 5.31 |
| N_zero_bit0 / 30 | 13.28 → 8.08 | 8.67 → 8.67 |
| N_zero_bit0 / 40 | 11.33 → 4.50 | 4.90 → 4.90 |

同条件的 **dev 6 首**（开发曲目，仅作对照）：TSM 基线 → 组合为 N_literal/30 6.72→1.56、N_literal/40 9.81→7.48、N_zero_bit0/30 6.86→1.92、N_zero_bit0/40 9.58→7.83；PSM 为 2.83→2.83、8.29→8.06、2.78→2.64、8.19→8.10。dev 的 30 bps 组合值（TSM 1.6–1.9%、PSM 2.6–2.8%）已接近原文目标（1.94/2.65），但独立 holdout 明显更差（8.3–8.6%）；这既说明开发集结果不能当证据，也说明原文的曲目/攻击条件可能比我们的 holdout 更有利。

## 相关脚本

- [compare_fixed_search_formula.py](../experiments/compare_fixed_search_formula.py)、[compare_oracle_formula.py](../experiments/compare_oracle_formula.py)、[oracle_conditions.py](../experiments/oracle_conditions.py)
- [align_prior_probe.py](../experiments/align_prior_probe.py)、[prepare_condition_profiles.py](../experiments/prepare_condition_profiles.py)
- [prepare_duration_profile.py](../experiments/prepare_duration_profile.py)、[decode_duration_profile.py](../experiments/decode_duration_profile.py)
- [search_prior_formula.py](../experiments/search_prior_formula.py)、[search_prior_conditions.py](../experiments/search_prior_conditions.py)
- [align_conditions_tsm.py](../experiments/align_conditions_tsm.py)、[align_metadata_check.py](../experiments/align_metadata_check.py)、[blind_alignment_probe.py](../experiments/blind_alignment_probe.py)、[aligned_fixed_probe.py](../experiments/aligned_fixed_probe.py)
- [native_optimization_20261220.png](native_optimization_20261220.png)

## 需要注意

- 所有“改进”都是**接收端扩展**，不是论文原方法；参数 λ 有 dev/holdout 依赖，不能当作通用最优。
- oracle 是诊断用的额外信息，不能计入正式成绩。
- 这些结果基于 12/6 首 FMA 替代曲、单 seed；不是作者数据，不能声称完整复现。
