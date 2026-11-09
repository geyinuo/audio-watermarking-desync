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
