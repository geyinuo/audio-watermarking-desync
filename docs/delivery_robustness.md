# 音乐被二次压缩后，水印还能读出来吗？

模拟一段音乐上传后再次转码，或转入低采样率的语音通道。使用 FFmpeg 做受控测试，未通过真实社交平台。所有结果都来自 Justin Callaghan 的 Kaleidoscope 同一首歌，原文件为 MP3，压缩次数只计写入水印后的新增编码。

![不同传输条件下的误码率](delivery.png)

## 结果

下表是读错的水印位数占比（%，越低越好），每格按 7 段音乐和 3 个水印种子等权平均。每列依次给出 30 / 40 位每秒的结果。原始数据见 [同强度](delivery_same.csv) 和 [降低强度](delivery_lower.csv)，其中 improved 和 worse 按相同片段、速率和种子配对计数。

|传输处理|默认 k=0.23|下移频段 k=0.23|下移频段 k=0.19|
|---|---:|---:|---:|
|无处理|0 / 0|0 / 0|0 / 0|
|一次 MP3|1.38 / 2.79|0.13 / 0.24|0.78 / 0.82|
|二次 MP3|24.51 / 22.48|2.14 / 3.06|3.68 / 5.79|
|16 kHz 往返|0 / 0|0 / 0|0 / 0|
|一次 MP3 后 16 kHz 往返|1.32 / 2.67|0.11 / 0.21|0.76 / 0.81|
|8 kHz 往返|42.75 / 45.73|0 / 0|0 / 0|
|一次 MP3 后 8 kHz 往返|42.97 / 43.99|0.14 / 0.24|0.76 / 0.80|

## 原因、收益和代价

- 默认嵌入区间为 3000–6000 Hz。8 kHz 采样只能保留至 4000 Hz，部分水印频率会被滤除。16 kHz 往返时两个速率都读对，支持带宽受限的解释。二次 MP3 的误码也增加，具体编码损失机制需要单独验证。
- 实验让收发双方预先约定将嵌入区间改为 1500–3000 Hz，计算步长的区间从 500–2500 Hz 改为 250–1250 Hz。解码无需原音频。两处同时变化，无法单独归因。原有水印无法事后切换频段修复。
- 42 组嵌入的平均信噪比从 31.03 dB 降至 29.57 dB。观察这个代价后追加 k=0.19，平均值回到 31.24 dB。信噪比仅比较传输前含水印音频和原音频，不能证明听感相同。
- 降低强度后，二次压缩的 42 对中 35 对改善，6 对变差，1 对持平。8 kHz 往返的 42 对全部改善。不同种子重复使用相同音乐，不能视为 42 首独立歌曲。下一步固定参数，用其他曲风盲测。
- 这项扩展只用于已知传输条件。此前[变调和变速对照](paper_choices_20261215.md)中频段下移有退化风险。保持论文复现和网页的默认参数不变。

## 复跑

在仓库根目录使用 Python 3.11+，安装项目依赖及 imageio-ffmpeg。输出目录必须是新目录。已有对应片段时可跳过 prepare_audio 一行。原音乐需自行提供。

```powershell
$music = "data/original/Justin Callaghan - Symmetry - 01 Kaleidoscope.mp3"
$starts = 0,55,65,115,125,145,155
foreach ($s in $starts) { python -m experiments.prepare_audio $music "data/check_$s.wav" --start $s --seconds 10 }
$clips = foreach ($s in $starts) { "data/check_$s.wav" }
python -m experiments.compare_delivery @clips --output results/delivery_same
python -m experiments.compare_delivery @clips --narrow-k 0.19 --output results/delivery_lower
```

每段 10 秒，44.1 kHz 单声道，种子 42、43、44。每次 MP3 编码为 64 kbps，第二次使用第一次解码的输出。降采样后恢复到 44.1 kHz 再提取。每次运行保存输入摘要 manifest.json、逐次结果 trials.csv 和汇总 summary.csv。两次运行共用默认对照，统计时只算一次。
