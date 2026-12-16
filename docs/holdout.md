# 六首新曲目的独立验证

固定上一轮的两套下移频段参数和相邻帧校正规则，再使用六首未参与选参的音乐。每首仅取第 5 至 15 秒。以下是本地扩展实验，不能与论文的六个曲风数据集逐项等同。

![六首新曲目经过两次 MP3 编码的误码率和嵌入音质](holdout.png)

## 传输实验

在 [单曲实验](delivery_robustness.md) 的基础上，沿用 64 kbps MP3、两档载荷和相同种子。每首的 30、40 位/秒各测三条水印，36 组配对，按组等权平均。信噪比在传输前测量，越高表示波形改动越小。误码率表示读错的位数占比，越低越好。

|条件|默认|下移 k=0.23|下移 k=0.19|
|---|---:|---:|---:|
|嵌入信噪比|32.21 dB|28.84 dB|30.70 dB|
|无处理|0%|0%|0%|
|一次 MP3|1.40%|0.30%|0.39%|
|两次 MP3|4.21%|0.82%|1.38%|
|16 kHz 往返|0%|0%|0%|
|8 kHz 往返|40.62%|0%|0.03%|
|MP3 后 8 kHz 往返|39.65%|0.28%|0.46%|

**适用范围**　8 kHz 往返时，下移至 1500–3000 Hz 让水印落在可保留的带宽内。两套下移参数各自的 36 组都改善。模拟降采样没有包含真实通话编解码或平台处理，不能推断具体平台的表现。

**反例与代价**　两次 MP3 后，k=0.19 有 22 组改善、2 组持平、12 组退化。按曲目平均，Choice 从 15.11% 降至 5.71%，但糖果仙子之舞从 0.04% 升至 0.93%，Pistachio 从 0.13% 升至 0.53%。新曲目平均信噪比下降 1.51 dB，上一轮接近等信噪比的结果不能推广。保留默认方案，不根据曲目事后挑选参数。

## 变速与变调为什么仍有误差

固定嵌入强度 0.23，按 0.8、0.9、1.1、1.2 倍等权平均，每格 72 次。每格依次为 **自动提取 / 相邻帧校正 / 已知目标频率** 的误码百分比。最后一项给解码器额外信息，仅用来定位原因。变调指定目标音高倍数，保持音高的变速指定 1。实际处理有失真，指定值不保证是最优值。

|处理工具|处理|30 位/秒|40 位/秒|
|---|---|---:|---:|
|librosa|变速|23.41 / 16.97 / 12.63|36.78 / 31.34 / 16.92|
|librosa|变调|26.29 / 19.24 / 12.65|36.70 / 29.75 / 15.38|
|Rubber Band 默认|变速|10.21 / 10.22 / 7.22|20.52 / 20.22 / 11.25|
|Rubber Band 默认|变调|14.63 / 14.56 / 9.51|20.39 / 19.80 / 11.56|
|Rubber Band 平滑|变速|7.53 / 7.26 / 6.94|17.47 / 13.59 / 11.44|
|Rubber Band 平滑|变调|10.08 / 8.18 / 8.16|20.94 / 13.03 / 10.69|

对同一段已处理音频，仅改变频率选择方式就能降低平均误码率，说明自动定位值得改进。已知目标频率后仍有误码，需继续区分帧边界偏移与帧内频谱变化。[相邻帧校正](temporal_comparison.md)在不同工具下收益差异明显。论文表 III 的本地对照见[之前的核对记录](paper_choices_20261215.md)。

## 复跑

在仓库根目录用 Python 3.11+ 安装 requirements-tooling.txt。首次运行通过 librosa 下载六首 HQ 示例，需联网；音频与中间结果只留在本地。混为单声道、重采样至 44.1 kHz，并把每段峰值统一为 0.8 后写为 PCM16。使用带 rubberband 滤镜的 FFmpeg。运行前确保以下实验输出路径未被占用。

```powershell
$env:LIBROSA_DATA_DIR="$PWD/data/librosa"
python -m experiments.prepare_holdout
$clips = (Get-ChildItem data/holdout/*.wav).FullName
python -m experiments.compare_delivery @clips --narrow-k 0.19 --output results/holdout_lower
python -m experiments.compare_delivery @clips --output results/holdout_same
python -m experiments.compare_temporal @clips --seeds 91 92 93 --output results/holdout_known.csv --workers 5
python -m experiments.summarize_holdout
```

汇总前核对曲目、种子、速率和全部实验条件，拒绝缺失、重复或默认结果不一致的记录。六个片段的名称与校验值见[输入清单](holdout_inputs.json)。查看[传输明细](holdout_delivery.csv)和[变速变调明细](holdout_temporal.csv)，同一默认结果只统计一次。
