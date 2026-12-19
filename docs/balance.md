# 随机水印的频段定位优化（12 月 18 日）

当多个频段的残差接近时，有些频段读出的水印几乎全为同一个值。对随机水印，这种情况出现的概率较小。我们在[原定位方案](location.md)上增加一个代价，降低这些频段的优先级。接收端只看候选频段读出的比特分布。网页对自动生成水印的变速、变调实验启用此规则，手填水印沿用原定位校正。默认提取结果依旧可查。

对 N 位水印，若候选解码有 m 个 1，则在原评分上加 max(0, |2m − N| − 2√N)² / (4N)。该门限为经验值。嵌入音频和承载位数相同，改动仅影响读取。另测过从 0、0.2、0.4、0.6 中选择邻帧校正强度，原六曲变调、变速误码率为 11.28%、11.04%，因此保留更简单的比特平衡方案。

|8 首音乐，平均误码率|默认复现|原定位校正|增加比特平衡|改善 / 持平 / 退化|
|---|---:|---:|---:|---:|
|变速|21.46%|15.19%|10.36%|94 / 475 / 7|
|变调|22.21%|16.03%|10.49%|103 / 470 / 3|
|换种子 117，变速|21.52%|13.74%|10.25%|28 / 164 / 0|
|换种子 117，变调|20.95%|14.96%|10.85%|28 / 164 / 0|

同一输入逐项配对，改善与退化相对原定位校正。每曲 10 秒，30 和 40 位/秒，0.8、0.9、1.1、1.2 倍，librosa、Rubber Band 默认与平滑三种设置等权。原有记录逐条核对一致，未处理的水印均读对。追加两曲的极端变调 0.6 和 1.4 倍单列为 wide。换种子只验证不同水印，八段音乐仍是原来的样本。与论文曲库和工具设置存在差异，结果仅用于本地方案比较。

## 复跑

按[定位实验](location.md)准备两组音频，在新输出路径运行。若 results 中保留原 location_six.csv 和 location_extra.csv，汇总会逐条校验旧成绩。汇总的 all 为原八曲，check 为种子 117。

```powershell
$six = (Get-ChildItem data/holdout/*.wav).FullName
$extra = @("data/location_extra/sweetwaltz.wav","data/location_extra/drese.wav")
$clips = $six + $extra
python -m experiments.compare_temporal @six --seeds 91 92 93 --output results/balanced_six.csv --workers 5
python -m experiments.compare_temporal @extra --seeds 94 95 96 --wide-pitch --output results/balanced_extra.csv --workers 5
python -m experiments.compare_temporal @clips --seeds 117 --output results/balance_check.csv --workers 5
python -m experiments.summarize_balance
```

[按速率和样本组查看结果](balance_summary.csv)
