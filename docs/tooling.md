# B 部分：工具与验证

在仓库根目录安装：`python -m pip install -r requirements-tooling.txt`。
运行独立测试：`python -m unittest discover -s tests -p test_tooling.py -v`。

支持 AM(gain=0.8)、AWGN(snr_db=20, seed=None)、LPF(fs=44100, cutoff=8000, order=6)、MP3(fs=44100, bitrate=128)。
MP3 优先使用 PATH 上带 libmp3lame 的 ffmpeg，否则使用 imageio-ffmpeg 自带的可执行文件。也可传入 ffmpeg 参数指定路径。
MP3 使用真实编码/解码，不强行截断或补齐输出；实验必须记录输出长度。
输入输出为一维 float64，不自动归一化、削波。AWGN 使用理论信号功率确定噪声方差，实测 SNR 有随机波动。

BER 返回 0 到 1 的比例。SNR 为 dB；完全相同返回正无穷，零信号存在误差时返回负无穷。
长度不同的信号不能直接计算此处 SNR；不要静默截断。ODG 尚未接入，不能用 SNR 冒充。

当前测试仅证明工具行为；真实音乐上的水印鲁棒性尚待实验验证。

## 最小实验

流程检查：`python -m experiments.run_experiments`。
正式音频：`python -m experiments.run_experiments --wav data/shared_10s.wav --output results/music.csv`。
可加 `--mp3`，需要 ffmpeg。固定 `--seed 42` 保证水印和噪声可重复。
默认合成白噪声仅验证流程；不是正式音乐实验，也不能据此声称复现论文趋势。
CSV 比较同一受攻击音频的固定频段与残差搜索，BER 为比例。
embedding_snr_db 是宿主与嵌水印音频之间的 SNR，不是攻击后的质量。
CSV 包含参数、来源、种子、长度和提取耗时；results/ 不入 Git。
无攻击任一提取模式 BER 非零时，保留 CSV 并以失败退出。

## 已完成的流程验证（2026-11-09）

输入为 2 秒合成白噪声，seed=42，64 bit，参数沿用 config.py。
8 项工具测试通过，其中包括真实 MP3 64/128 kbps 编码解码。

| 攻击 | 固定频段 BER | 搜索 BER |
|---|---:|---:|
| 无攻击 | 0 | 0 |
| AM 0.8 / 1.2 | 0 | 0 |
| AWGN 15 / 20 dB | 0 | 0 |
| LPF 8 kHz | 0 | 0 |
| MP3 64 kbps | 0.578125 | 0.531250 |
| MP3 128 kbps | 0.031250 | 0.031250 |

嵌入 SNR=34.649 dB。这是单个合成输入的冒烟检查，不是正式音乐实验或论文趋势结论。
64 kbps 的高 BER 如实保留；后续应在约定的音乐、多个随机种子上验证。
未接入 ODG，尚未完成 PSM/TSM 与完整攻击集。

## 扩展攻击与重复测试

`python -m experiments.run_experiments --extended --mp3 --repeats 3 --output results/check.csv`

每个随机种子单独输出 CSV，种子依次为 42、43、44。合成模式下，宿主与水印均随种子变化；WAV 模式宿主固定。
`--extended` 添加 MF(window=3)、RS(44100→22050→44100)、RQ(8 位有符号量化)、CRP(从中部删除 1% 样本)。
RS 是降采样再恢复原采样率，输出长度保持不变；它不同于变调攻击。
RQ 对超出 PCM 范围的输入会饱和；CRP 真正删除片段，不补零。
这些是明确指定的工具实现，参数尚需与论文实验逐项核对。

扩展流程检查：12 项工具测试通过。seed=42 合成输入上，MF 固定/搜索 BER 为 0.765625/0.375，CRP 为 0.140625/0.140625，RS 与 RQ 为 0。
这仍是单次合成流程验证，不代表正式鲁棒性结论。

## 汇总多次实验

`python -m experiments.summarize results/repeat_seed42.csv results/repeat_seed43.csv --output results/summary.csv`

输出各攻击、提取模式下 BER 的均值、样本标准差、最小与最大值。
单次实验的标准差留空，避免把没有重复试验误报为零波动。
不同来源和算法配置分组；相同来源、参数、攻击、模式和种子的重复记录会报错，避免重复统计。
合成模式下种子同时影响宿主与水印，统计波动包含这两方面的变化。

## 实验可追溯记录

每个结果 CSV 同时生成 `.manifest.json`，保存算法参数、随机种子、攻击配置、Python 与依赖版本、Git HEAD、实际输入波形及水印比特的 SHA-256。
校验值用于确认双方是否使用相同的实际输入；音频哈希针对解码后的单声道 float64 波形，而非原始文件字节。
Git HEAD 不包含未提交改动，正式实验应在干净工作区运行并保留清单。

## 理想缩放扫描（2026-11-13）

运行：`python -m experiments.run_experiments --scaling --repeats 3 --output results/scaling.csv`。
SCALE_RESAMPLE(factor=L) 使用 Fourier 重采样，把样本数改为 round(N/L)，保持解释采样率不变。
所以时长和音高同时改变；它不是保时长 PSM，也不是保音高 TSM。
输出分别比较固定频段与残差搜索，其他算法参数相同。

2 秒合成白噪声、64 bit、种子 42/43/44，平均 BER：

| 缩放 L | 固定频段 | 残差搜索 |
|---|---:|---:|
| 0.8 | 27.0833% | 0% |
| 0.9 | 9.3750% | 0% |
| 1.0 | 0% | 0% |
| 1.1 | 13.5417% | 0.5208% |
| 1.2 | 24.4792% | 0% |

这是理想模型下的流程检查和对比参照，尚不能宣称复现论文 Fig.4。
下一步需核对论文设置，接入真实保时长变调、保音高变速，并使用双方约定的音乐。
新增测试验证了缩放后的长度和正弦主频变化；不修改 A 的核心算法。

## 真实变调与变速

安装更新后的 requirements-tooling.txt 后使用 `--desync` 扫描 0.8/0.9/1.1/1.2。
PSM 使用 librosa.effects.pitch_shift 保持长度；TSM 使用 time_stretch，factor 为速度比而非时长比。
这些具体工具实现尚未确认与论文一致。阶段结果与队友沟通事项见 b_progress.md。

## 按论文设置单次参数

`python -m experiments.run_experiments --wav data/shared_10s.wav --bps 30 --k 0.13 --desync --repeats 3 --output results/music.csv`

`--bps` 根据实际输入秒数计算比特数（四舍五入，最少 1 bit），与 `--n-bits` 互斥。
`--k` 仅覆盖本次传入 A 接口的参数副本，不修改共享 config.py。实际比特数与 k 写入 CSV 和实验清单。

## 错误率对比图

先汇总：`python -m experiments.summarize results/scaling_seed42.csv results/scaling_seed43.csv results/scaling_seed44.csv --output results/scaling_summary.csv`。
再绘图：`python -m experiments.plot_results results/scaling_summary.csv --output results/scaling_comparison.png`。
同一张图只接受同一来源和算法配置，防止混合不同实验；每个攻击必须同时有固定/搜索结果。
纵轴将 BER 比例转换为百分数，误差线为样本标准差，单次测试不绘制误差线。
合成测试图自动标注 smoke test，不命名为论文图表。正式数据仍需核对实验条件。

## 正式音乐批量实验入口

准备 44.1kHz WAV 后，复制并调整 experiments/music_plan.example.json。sources 路径相对计划文件，列出强度、每秒比特数、种子和攻击套件。
预览：`python -m experiments.batch experiments/music_plan.example.json --output-dir results/music_batch_01 --dry-run`。
执行时去掉 `--dry-run`。输出目录必须不存在，防止覆盖旧实验。
默认示例共 18 个试验；这是参数扫描示例，不代表已经完整匹配论文所有图的设置。
每个试验保存 CSV、清单与日志，batch.json 记录状态；单个失败仍继续其余试验，最终以非零状态报告失败。
运行前必须先确认共享音乐与队友一致。当前仓库尚未提供该音乐，不能把示例计划视为正式实验结果。

## 准备共享音乐

`python -m experiments.prepare_audio 原始音乐.wav data/shared_10s.wav --start 20 --seconds 10`

从指定起点截取音乐、双声道取平均、重采样为 44.1kHz、写为单声道 PCM16。支持 soundfile 可解码的输入格式。
不自动调整音量；可能削波时明确报错。素材不足指定时长、目标已存在时拒绝执行。
旁边生成 .source.json，记录来源、采样率、截取位置与文件哈希。音频和清单放 data/，按约定不上传 Git。
请与队友共享同一输出文件及清单；正式音乐应由双方确认，合成声音不替代正式数据集。

## 批次结果一键整理

`python -m experiments.analyze_batch results/music_grid_20261124/run`

校验批次已全部成功后，按素材、k和bps分组，生成逐攻击汇总CSV、对比图及总览overview.csv。
analysis目录必须不存在，防止覆盖旧分析。运行成功不代表所有攻击性能达标。

## 论文诊断指标（等待A的数据接口）

`metrics.correlation(reference, received)` 计算两组等长逐帧特征的 Pearson 相关系数，返回 -1 到 1；常量向量或少于两项时明确报错，不把未定义值伪造为0或1。
`metrics.scaling_error(true_factor, estimated_factor)` 计算缩放系数绝对误差。
这两项只计算传入数据，不实现或复制A的算法。Fig.4正式公式仍需对照论文具体相关性定义，不能把所有相似性指标视为等价。
接入需A返回嵌入后逐帧中频奇异值、攻击后固定/搜索逐帧特征及搜索估计L。当前BER实验仍可用原接口运行。

## 接收A导出的诊断数据

`python -m experiments.evaluate_diagnostics results/features.npz --output results/diagnostic_metrics.json`

NPZ包含 reference_features/fixed_features/searched_features（三组对齐的逐帧一维特征）、true_factor/estimated_factor（标量）。
数据由A的核心实现导出，B不复制内部频段计算。使用 allow_pickle=False；缺字段、无效相关系数、目标已存在均明确报错。
Pearson定义仍需与论文具体公式确认；接口测试的构造数据仅验证计算，不作为论文实验结果。

## 试听与外部质量评价输入

单次命令加 `--export-audio`，在CSV同名目录导出host.wav、watermarked.wav、exact_arrays.npz和quality_input.json。
WAV为float32，不自动削波/归一化；精确float64数组保存在NPZ，峰值和超出PCM范围的数量明确记录。
外部PEAQ对采样率、位深等的要求必须由真实后端确认。此功能不产生ODG，也不伪造质量得分。
导出目录已存在会报错，建议使用新输出文件名。

## PQevalAudio同源工具初次运行（2026-11-25）

本地依赖：McGill PQevalAudio-v1r0，MATLAB R2024b。工具本体在仓库外，不入Git。
兼容层 experiments/matlab_compat/wavread.m 只适配size查询和片段读取；工具副本中PQ函数调用按实际文件名统一大小写。
原始与水印精确波形都用同一resample_poly(160,147)转48kHz，float32 WAV不削波/不归一化，再交给工具。
样本：Kaleidoscope 20–30秒，k=0.23、30bps、seed42。
原声与自身：ODG=+0.214；原声与水印音频：ODG=-0.268（原始输出，均未截断）。
自比较结果不是严格0，说明不能把近似输出当作理想标尺；此处只证明同源工具已跑通及得到单样本初步结果。
日志：results/peaq_final.log。后续需增加已知失真对照、记录工具补丁与输入校验后批量接入，不能直接宣称ODG模块全部完成。

## 可重复的ODG评价命令

`python -m experiments.evaluate_quality results/quality_inputs_20261125/exact_arrays.npz --tool-dir 外部PQevalAudio目录 --matlab D:/MATLAB/bin/matlab.exe --output-dir results/新的质量评价目录 --control`

输入仅接受本项目44.1kHz实验导出的精确数组；工具固定将参考和水印音频同样转48kHz float WAV，不调整音量。
输出包含MATLAB脚本、完整日志、WAV与原始ODG JSON；新目录禁止覆盖，失败不伪造得分，最长运行600秒。
control增加固定种子0dB AWGN作为明显失真对照，用于检查排序，不能代替标准一致性测试。
外部工具必须单独安装：McGill PQevalAudio-v1r0，兼容路径加入本项目wavread.m；旧工具中PQ开头的函数调用统一为对应.m文件名大小写，保留其他计算。
工具源码不进本仓库。首次运行前应记录原包来源与本地修复；结果记录工具文件校验值。

## 从现有参数批次补充ODG

`python -m experiments.quality_batch results/music_grid_20261124/run/batch.json --seed 42 --tool-dir 外部PQevalAudio目录 --matlab D:/MATLAB/bin/matlab.exe --output-dir results/新的质量批次目录`

每个参数组只选指定种子，从原CSV读取实际算法参数，调用既有embed接口重建水印音频。
重建SNR必须与原记录一致，否则停止，避免把不同代码/素材的质量结果接到旧实验上。
这是数值一致性检查而非波形完全一致证明；更严格复跑应使用原始精确数组与源码版本。
逐组保存数组、MATLAB日志、工具文件哈希、原始ODG，以及quality_summary.csv。
每组均保留自比较得分。此批质量结果为单种子，不能称多种子ODG均值。

## JIT及论文表III参数补齐（2026-12-03）

已目视核对论文第13页表III：JIT=1/100，CRP=10%，30/40bps。
本实现JIT每完整100样本块随机删除1样本，尾部不足100保持；随机种子可复现。
论文表中比例明确，具体删/插操作和裁剪布局仍不明确，本文采用明确的操作约定，不能宣称与作者工具逐样本等价。
CRP随机起点连续删除10%，不补零；与旧extended套件的中间删除1%并存，结果分别标注。
命令加 `--table3 --desync`，批量计划attacks可加table3。

## 从原始包复现PEAQ兼容副本

下载McGill PQevalAudio-v1r0后解压，定位含PQevalAudio.m的目录。
`python -m experiments.prepare_peaq 原始工具目录 新的兼容副本目录`
仅在新副本统一PQ函数调用与文件名的大小写，保存compatibility_changes.json，不修改原件。
质量评价命令的--tool-dir指向新副本；本项目运行时另加入matlab_compat/wavread.m。
未在本仓库分发第三方工具、MATLAB或音频。既有旧精确数组未含fs字段，按已记录44.1kHz处理；新导出显式写入fs并校验。
