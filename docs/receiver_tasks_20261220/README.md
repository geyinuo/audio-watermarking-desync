# R5 / R4 / R6 可复查结果

R5 是默认关闭的接收端扩展，调用 `extract_formula(..., noise_compensation=True)`。只改变频带范数的噪声能量补偿，沿用原有候选网格、残差和量化判决。无需原音频、攻击类型或真实噪声级。接收器使用高频 MAD 估计白噪声，适用性尚未扩展到有色噪声、复合攻击。

运行命令（输出目录必须不存在）：

```powershell
& results/compat-venv/Scripts/python.exe -m experiments.receiver_tasks --output docs/receiver_tasks_new
& results/compat-venv/Scripts/python.exe -m experiments.receiver_tasks --output docs/receiver_medium_new --input-dir data/fma_matched --noise-only
& results/compat-venv/Scripts/python.exe -m unittest discover -s tests -q
```

## R5

FMA-full：24 个嵌套时长片段、2 种量化解释、种子 711/712、NONE/AWGN25/20/15，共 **384 项配对条件**。相同含水印音频与噪声分别交给两个接收器。30/40 bps 按原表体裁分组；每格 24 条记录等权，嵌套片段与不同种子不算独立录音。

| 配置 | bps | AWGN15 基线 BER | 补偿 BER | 补偿最差单项 |
|---|---:|---:|---:|---:|
| N_literal | 30 | 13.705% | 0.071% | 0.444% |
| N_literal | 40 | 15.881% | 0.019% | 0.250% |
| N_zero_bit0 | 30 | 27.794% | 0.171% | 0.778% |
| N_zero_bit0 | 40 | 25.810% | 0.111% | 1.000% |

NONE、AWGN20、AWGN25 补偿后全部为零；384 项无提取失败、无 BER 退化。seed=711 的 **192 项基线与旧 CSV 完全一致**，见 [基线核验](baseline_parity.json)。上表是两个种子的均值，所以不能直接拿旧单种子的 17.127% 当上表基线。

冻结实现后追加 FMA-medium 12 首约 30 秒截段，两个种子共 **192 项配对条件，补偿后全部零误码**。这批与 full 存在同曲不同截段的重叠，也含额外曲目；不能称 12 首全部独立留出。没有按结果挑选样本。

数据：[逐项](noise_trials.csv)、[汇总](noise_summary.csv)、[medium 逐项](medium_validation/noise_trials.csv)、[medium 汇总](medium_validation/noise_summary.csv)。CSV BER 均存比例；没有在这一轮重新测 ODG，也没有修改嵌入波形。

## R4

从已有 768 条记录按 `(source, profile)` 去重到 48 个嵌入，与 `quality.json` 逐项核对一致。没有重新运行 PEAQ。

- 原音自比较 ODG 为 **0.194～0.213**，未发现工具对原音也给出很差评分的情况；这不等于完成工具标准认证。
- SNR 与 ODG 的描述性 Pearson 相关为 **0.491**：全局 SNR 对音质只提供部分解释，不能把 SNR 匹配当作 ODG 匹配。嵌套数据不用于独立样本显著性推断。
- 体裁对应的单首录音差异很大：N_literal 的 Jazz 四时长平均 **−3.666**，Pop **−1.602**；Classical **−3.663**。N_zero_bit0 在 Jazz/Classical 上没有改善，在 Pop/Blues 上较好。每体裁只有一首 full 录音，不能归因为体裁本身。
- full 与 medium 截段内容不同；本分析的 k 固定，无法区分内容、局部能量和强度匹配的因果贡献。不能证明“只要缩短时长”或“提高 SNR”就能消除差距。下一步若做新实验，应先针对最差录音的弱能量帧定位失真。

数据：[48 个嵌入](quality_embeddings.csv)、[时长汇总](quality_summary.csv)、[逐曲分布](quality_by_track.csv)、[检查](quality_checks.json)。

![SNR 与 ODG](quality_scatter.png)

## R6

已重算旧 FMA 裁剪 CSV 的 **192 项**，验证“保留位错误 + 擦除全部计错”与原 `worst_case_ber` 一致；[逐项指标](crop_historical_metrics.csv)、[汇总](crop_summary.csv)。

另用 full 的六首 10 秒片段、两个种子，对单段随机删除 10% 做 **12 项实际抽验**：保留位全为零误码，30 bps 擦除/全长错误上界为 **10.333%**，40 bps 为 **10.250%**。[抽验结果](crop_spotcheck.csv)。这些不是旧 medium 30 秒样本，因此不能要求擦除比例恰好等于旧 10.09%。

指标定义：`full_error_with_erasures = erasure_rate + (1-erasure_rate)*retained_ber`，即缺失位全部计错，也是任意填补缺失位后的 BER 上界；随机填补的期望 BER 是 `erasure_rate/2 + (1-erasure_rate)*retained_ber`，并非实际恢复成绩。**只有保留位无错时，擦除率本身才等于该上界。**

仍要求准确 `original_samples`、单段连续删除。未验证多段或复合处理，未恢复删除的比特，不能直接与论文 CRP 比较。

验证：92 项测试通过；包括关闭补偿时不估噪、零噪声补偿保持结果一致、参数不被修改，以及与既有 2N 接收器的补偿结果一致。输入哈希与种子见 [manifest](manifest.json) 和 [medium manifest](medium_validation/manifest.json)。
