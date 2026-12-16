# 水印定位改进记录（2026-12-16）

本轮仅修改实验解码器。论文默认算法、网页默认行为、嵌入信号、搜索范围和步长不变。上轮的[六曲对照](holdout.md)与[原相邻帧校正](temporal_comparison.md)保留。

## 改动和结果

在相邻帧校正之后，对每个候选频率倍数 L 的原残差总分加上 √(N/192) × (2 log₂ L)²，N 是水印位数。越偏离原频率，候选就需要越明显的残差优势才能胜出。保留全部候选，不读取真实倍数、工具类型、原声或正确水印。尺度来自假设单帧归一化距离在 0 到 1/4 间均匀分布时的方差，是经验选取。该项为自主扩展。

|样本与处理|配对数|论文默认实现|相邻帧校正|再加定位规则|相对相邻帧改善 / 持平 / 退化|
|---|---:|---:|---:|---:|---:|
|原六曲变调|432|21.51%|17.43%|15.33%|50 / 361 / 21|
|原六曲变速|432|19.32%|16.60%|13.68%|49 / 378 / 5|
|新两曲变调|144|24.33%|19.85%|18.12%|17 / 115 / 12|
|新两曲变速|144|27.87%|22.51%|19.72%|16 / 127 / 1|
|新两曲变调 0.6 倍|36|46.81%|46.81%|46.77%|2 / 33 / 1|
|新两曲变调 1.4 倍|36|25.26%|22.47%|22.43%|3 / 29 / 4|

前四行按 0.8、0.9、1.1、1.2 倍，30、40 位/秒，三个水印种子和三种处理设置等权平均。每对解码器收到完全相同的音频。表中为误码率，越低越好。配对数含同一曲目的重复处理。未处理的音频全部正确读回。原六曲重跑时，先前记录的各列逐条一致。

**定位本身是否改善**　原六曲变调时，相邻帧方案与新方案的平均倍数绝对偏差分别为 0.1071、0.0770，保持音高的变速分别为 0.0839、0.0507。用目标倍数评价定位，变速的目标取 1。评价信息不进入解码。

**保留边界**　两首新曲在固定规则后才测试。中等变化下两组曲目的平均误码率都下降，但多数配对不变，个别变差。极端变调几乎无收益，0.6 倍时定位偏差还从 0.3178 增到 0.3222。暂不切换默认解码器，也不把这些数据当作达到论文指标的证据。

## 复跑与追溯

先按[六曲验证](holdout.md)准备环境和 data/holdout。额外样本为 librosa 的 sweetwaltz 和 drese，均取第 5 到 15 秒，详见[校验清单](location_inputs.json)。选择尚未被占用的实验输出路径，以下命令按首次运行编写。

```powershell
$env:LIBROSA_DATA_DIR="$PWD/data/librosa"
python -m experiments.prepare_holdout --extra
$clips = (Get-ChildItem data/holdout/*.wav).FullName
python -m experiments.compare_temporal @clips --seeds 91 92 93 --output results/location_six.csv --workers 5
python -m experiments.compare_temporal data/location_extra/sweetwaltz.wav data/location_extra/drese.wav --wide-pitch --seeds 94 95 96 --output results/location_extra.csv --workers 5
python -m experiments.summarize_location
```

[汇总 CSV](location_summary.csv) 中 baseline、adjusted、localized 依次代表默认、相邻帧、相邻帧加定位。pct 是误码百分比，mae 是频率倍数平均绝对偏差。engine 为 all 的行已合并三种工具设置，勿与分项重复计算。known_frequency_ber 仅保留在逐次结果里用于诊断。
