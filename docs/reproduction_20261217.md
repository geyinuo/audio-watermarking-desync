# 论文复现阶段报告：本机实跑（2026-12-17）

本轮完成替代音乐上的核心算法、常见攻击、失同步攻击及诊断实验。结果显示部分机制有效，但不能声称完整复现论文性能。没有根据测试结果更改默认算法或挑选最有利设置。

## 1. 本轮实际完成

- 1,188 个主实验条件：6 首音乐 × 2 档速率 × 3 个种子；k=0.15 测无攻击、PCM16、PSM/TSM，k=0.23 加常见攻击、JIT 和裁剪。每条同时输出固定/搜索/已知频率三种结果。
- 264 个时长条件：同一首 fishin 从第 5 秒起截取 10/30/60/120 秒；两档强度、两档速率、seed42。片段重叠，不能视为独立歌曲，也不能把差异只归因于时长。
- 336 个公式解释对照：fishin 10/30 秒、2N/N 频段映射、nearest/rounded_positive、两档速率、三个种子。所有组沿用均值 Gamma。
- 324 个攻击工具条件：6 首音乐、30/40 bps、seed42、librosa/Rubber Band 默认/Rubber Band smooth；本报告仅统计原始默认解码器，额外校正结果留在原始 CSV 中。
- 原有 64 项 unittest 全部通过；新旧实验入口的 44 条解码记录一致；108 条 librosa 工具对照与主实验一致。
- 主实验与时长实验的 176 个无攻击/PCM16 条件均正确读回，嵌入浮点波形均未越界。此处不是所有攻击都通过。

## 2. 实现与实验约定

当前基线采用 DCT-II 正交归一化、2N 物理频段、低频特征均值 Gamma、nearest 正量化标记、正文式（28）归一化残差、Logistic 置乱与异或。求和/均值、下标与式（17）–（18）的解释仍待作者确认。诊断用目标频率不参与自动搜索。

采样率 44.1 kHz；30/40 bps；搜索 [0.5,1.5] 步长 0.02；PSM/TSM 0.8/0.9/1.1/1.2；主实验 seeds42/43/44。输入为 PCM16，嵌入和攻击在 float64 中进行，PCM16 往返另列。PSM 保时长，TSM 保音高；TSM 的目标频率因子取 1，而非播放速率。

六曲为 librosa HQ 示例 brahms/choice/fishin/nutcracker/pistachio/vibeace，各取 5–15 秒、混为单声道、峰值规范为 0.8。时长及公式实验使用 fishin 原幅度。不是论文六曲风原数据；无原文外部基线和本轮 ODG，不与原文作严格同数据优劣比较。

## 3. 主结果

BER 为百分比。各曲等权；同一曲内种子和攻击倍数等权。已知频率列仅用于诊断。

|k|bps|攻击|固定频段|残差搜索|已知频率（诊断）|
|---|---|---|---:|---:|---:|
|0.15|30|PSM|29.94|30.58|18.17|
|0.15|30|TSM|18.15|33.62|18.15|
|0.15|40|PSM|32.63|42.82|21.39|
|0.15|40|TSM|22.08|44.82|22.08|
|0.23|30|PSM|25.15|26.19|12.98|
|0.23|30|TSM|13.35|29.59|13.35|
|0.23|40|PSM|28.12|38.78|16.31|
|0.23|40|TSM|17.12|41.19|17.12|

![主结果](reproduction_20261217/comparison.png)

k=0.23 的常见攻击：

|攻击|30 bps 搜索 BER|40 bps 搜索 BER|
|---|---:|---:|
|NONE|0.00|0.00|
|PCM16|0.00|0.00|
|AM08|0.00|0.00|
|AM12|0.00|0.00|
|RS|0.00|0.00|
|LPF|0.00|0.00|
|RQ|2.56|0.11|
|AWGN15|50.35|50.71|
|AWGN20|30.94|34.25|
|AWGN25|24.39|23.28|
|MF|1.44|1.26|
|MP3_64|1.52|1.28|
|MP3_128|0.06|0.03|
|JIT|1.31|0.47|
|CRP10|49.00|49.53|

## 4. 一个可以亲自检查的案例

Brahms，10 秒、300 bit、seed42、k=0.23、PSM1.2：固定 BER=26%，搜索 BER=13.67%；选中因子恰为 1.2，已知频率 BER 也为 13.67%。相关系数由约 0.9005 升到 0.9655，步长为无攻击参考的约 0.7254 倍。因此此例中搜索机制确实有帮助，但定位正确仍无法完全解码。不能将所有误码归因于搜索步长。

音频、比特串、参数、逐候选残差和特征数组位于 `results/reproduction_20261217/example_k0.23/`。另保留 k=0.15 的同案例。

![残差](reproduction_20261217/case_residuals.png)

## 5. 攻击工具对照

编码器和默认解码器固定，只换攻击工具；各工具都保留，不按 BER 选最佳。种子只有 42，不能直接与三种子主表比较均值。

|工具|PSM 30|PSM 40|TSM 30|TSM 40|
|---|---:|---:|---:|---:|
|librosa|28.51|37.82|29.22|37.67|
|rubberband|16.03|24.18|9.35|19.46|
|rubberband_smooth|9.39|20.80|8.51|19.36|

![工具对照](reproduction_20261217/engines.png)

工具差异显著影响结果，但尚未确认作者工具，也不能据此宣称已达到论文表现。

## 6. 公式解释与时长对照

fishin 10 秒，k=0.23，两个速率与三个种子等权；PSM/TSM 再对四个倍数等权。

|下标|量化|15 dB 噪声|PSM|TSM|裁剪|
|---|---|---:|---:|---:|---:|
|2N|nearest|53.54|15.26|16.21|50.04|
|2N|rounded_positive|59.49|17.13|20.94|49.31|
|N|nearest|2.69|15.65|15.20|49.15|
|N|rounded_positive|0.53|23.55|23.63|49.17|

N 解释在本片段明显改善加噪结果，但没有同时解决变调、变速和裁剪；两种量化造成的音质代价也不同，不能仅依误码率选版本。原始 CSV 保留 SNR。

|时长|PSM|TSM|15 dB 噪声|裁剪|
|---|---:|---:|---:|---:|
|10s|14.98|15.74|45.38|48.29|
|30s|14.76|18.41|61.33|47.69|
|60s|18.79|27.13|61.61|49.57|
|120s|18.87|35.59|63.99|49.89|

## 7. 复跑与局限

以下 PowerShell 命令在仓库根目录运行。使用现有独立 Python 3.11 环境；输出目录须未存在。

```powershell
$py = ".\results\compat-venv\Scripts\python.exe"
$env:LIBROSA_DATA_DIR = "$PWD/data/librosa"
& $py -m experiments.prepare_holdout
$clips = (Get-ChildItem data/holdout/*.wav).FullName
& $py -m experiments.reproduce_core @clips --output results/reproduction_new --workers 3
& $py -m unittest discover -s tests -q
```

时长准备调用 experiments.prepare_audio，从 data/librosa 的 fishin 源音频 start=5 截取 10/30/60/120 秒。公式对照命令：

```powershell
& $py -m experiments.audit_paper_choices data/duration/fishin_10s.wav data/duration/fishin_30s.wav --output results/formula_new.csv
& $py -m experiments.compare_temporal @clips --seeds 42 --workers 3 --output results/engines_new.csv
```

本轮没有可用的 MATLAB/PQevalAudio 后端，因此未生成新 ODG。输入曲目和攻击实现没有与作者完全对齐；Fig.4/5 仅提供相关性和定位诊断，未完成其原始参数网格；没有复现外部方法。已知频率是诊断额外信息，不能当作正式成绩。测试通过不等于论文结果复现成功。

下一步应优先核实公式与一个作者数值案例；当前证据已把问题收窄到频带定位、特征/步长扰动、攻击工具和公式解释，而非缺少嵌入/提取代码。

数据和版本清单：[manifest](reproduction_20261217/manifest.json)；验证记录：[validation](reproduction_20261217/validation.json)；逐条件结果：[trials](reproduction_20261217/trials.csv)。
