# 强白噪声下的水印提取改进

这是在论文复现基础上增加的可选功能。默认关闭。表 II、表 III 的原始结果仍按默认算法报告。

## 方法

正交 DCT 下，白噪声会给每个系数增加期望能量。一个有 m 个系数的频段，其能量平均增加 m 倍噪声方差。直接对带噪频段求范数会使水印标记向上偏移，且搜索可能偏向错误频段。此前的 [分段实验](noise_blocks_20261215.md) 记录了偏移现象。

用接收信号最高 10% 频率的 DCT 系数绝对值中位数除以 0.67449 估计高斯噪声标准差。计算低频和水印频段范数时，在平方和中减去 m 倍估计方差，下限为零，再开方。搜索和最终判决共用同一规则。提取端不使用干净音频、原始比特、真实噪声级或攻击标签。嵌入信号不变。

## 配对结果

每格为默认 / 改进的误码百分比，越低越好。Kaleidoscope，44.1 kHz，k=0.23，加密水印，自动搜索。每次将同一带噪波形分别交给两种提取器，按种子 42、43、44 等权平均。共 3 个片段 × 2 个速率 × 3 个种子 × 4 个条件。未加噪的 18 组均为 0 / 0。

|原曲位置|bps|15 dB|20 dB|25 dB|
|---|---:|---:|---:|---:|
|20–30 秒|30|1.222 / 0.333|0 / 0.222|0 / 0.222|
|20–30 秒|40|1.167 / 0.333|0 / 0.167|0 / 0|
|20–50 秒|30|91.593 / 1.333|0.148 / 0.333|0 / 0.296|
|20–50 秒|40|87.889 / 2.083|0.194 / 0.250|0 / 0.056|
|80–110 秒|30|47.630 / 0|0 / 0|0 / 0|
|80–110 秒|40|55.500 / 0.083|0.028 / 0|0 / 0|

第三个片段没有参与最初的排查，但仍来自同一首歌。前两个片段重叠。不能把这些结果推广到其他曲目。较弱噪声下出现小幅退化。若高频含大量音乐、噪声有色或输入接近纯噪声，估计可能失准，甚至扣除过多能量导致提取失败。这项改进未验证变速、变调及裁剪，也无法确认原作者使用过类似方法。

## 复跑

先按 [表 II](table2_results.md) 准备前两个 WAV。新片段和结果使用未占用路径。已有第三段时跳过准备命令。

```powershell
python -m experiments.prepare_audio "data/original/Justin Callaghan - Symmetry - 01 Kaleidoscope.mp3" data/holdout_80_110.wav --start 80 --seconds 30
python -m experiments.compare_noise data/shared_kaleidoscope_10s.wav data/shared_kaleidoscope_30s.wav data/holdout_80_110.wav --output results/noise_compare_20261215.csv
```

CSV 中 baseline 和 compensated 均为误码比例，乘 100 得到百分比。另可单独运行改进版，去掉 --noise-compensation 即为默认算法。

```powershell
python -m experiments.run_experiments --wav data/shared_kaleidoscope_30s.wav --bps 30 --k 0.23 --seed 42 --encrypt --noise-compensation --output results/noise_demo.csv
```
