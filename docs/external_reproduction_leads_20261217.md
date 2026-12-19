# 公开资料检索与复现线索（2026-12-17）

## 检索结论与边界

目标：Audio Watermarking Scheme Based on Improved QIM and Residual-Guided Scaling Factor Against Desynchronization Attacks，DOI 10.1109/TASLPRO.2025.3622940。

按完整标题、Residual-Guided Scaling Factor、作者姓名/单位、中文关键词，以及 GitHub/CSDN/知乎站点限定检索。本次未找到可核验的目标论文官方源码、独立第三方复现或详细公式勘误。检索不到不等于证明不存在。IEEE DOI 页面本次工具访问失败，不能据此断言没有补充材料。

[ResearchGate 论文条目](https://www.researchgate.net/publication/396656783_Audio_Watermarking_Scheme_Based_on_Improved_QIM_and_Residual-Guided_Scaling_Factor_Against_Desynchronization_Attacks)能核对题名、作者和 DOI，但不是复现报告。科研通、Eurekamag 等命中主要为书目/摘要，不作为实现正确性的证据。用户自己的 geyinuo/audio-watermarking-desync 仓库也不属于独立验证。

以下资料是相关方法和实验工具，均不等于目标论文源码。本轮只检查公开页面和源码，未安装或执行第三方实现。

## 1. 原文对比方法 FSVC 的第三方代码

- [仓库](https://github.com/kosta-pmf/audio-watermarking)
- [实现文件](https://github.com/kosta-pmf/audio-watermarking/blob/main/fsvc_watermarking.py)
- [MIT 许可证](https://github.com/kosta-pmf/audio-watermarking/blob/main/LICENSE)

README 明确对应 2021 年 Frequency Singular Value Coefficient Modification 论文，即目标论文参考文献 [34]。可以作为外部基线的起点，不是目标论文作者代码，也没有据此确认达到 FSVC 论文数值。

静态检查发现：嵌入和提取函数内存在 `gamma1 = gamma1 * sr/44100`，Python 将 gamma1 视为局部变量，右侧在赋值前读取，会触发 UnboundLocalError；gamma2 同类。encrypt_watermark 中循环引用未定义的 n。采样率换算、分帧和频段端点也须按 FSVC 原文复核，不能仅修运行错误后就称正确复现。

建议：独立适配并记录修订，先通过无攻击闭环和频段纯音验证，再用相同音频、相同攻击、30/40 bps 和相近 ODG 与当前方法比较。固定频段提取仍保留为自身消融。

## 2. 攻击工具差异的公开依据与参考实现

[librosa phase_vocoder 官方文档](https://librosa.org/doc/main/api/generated/librosa.phase_vocoder.html)说明该实现偏向教学参考、不处理瞬态，并推荐 Rubber Band 作为较高质量实现。这支持检验攻击工具差异，不能证明目标论文用了 Rubber Band，也不能说明换工具必然降低 BER。

- [AudioLabs TSM Toolbox](https://audiolabs-erlangen.de/resources/MIR/TSMtoolbox/)：MATLAB 参考实现，包含 WSOLA、phase vocoder、HPSS 和变调示例。
- [同研究团队 libtsm](https://github.com/groupmm/libtsm)：Python 重实现，可作为当前 Python 工程的候选工具。

已有本地记录含 Rubber Band 对照，因此新增实验优先考虑此前没有覆盖的 WSOLA/相位锁定/HPSS，不重复宣称换工具已经解决问题。外部算法参数的伸缩倍数可能表示时长比，而本项目 TSM factor 表示播放速率，接入时必须用输出长度和纯音主频校验，不能直接照搬数值。

建议最小矩阵：固定音频与水印，k=0.23，30/40 bps，0.8/0.9/1.1/1.2 倍；比较各攻击实现的输出长度、特征相关性、Gamma 比值、估计 L、固定/搜索 BER。工具和算法参数在运行前确定，保留全部结果，不按最低 BER 事后挑选工具。已知目标 L 仅为诊断对照。

## 3. RAW-Bench：实验管线参考及纠错实例

- [SonyResearch/raw_bench](https://github.com/SonyResearch/raw_bench)
- [公开勘误](https://github.com/SonyResearch/raw_bench/blob/main/docs/2026-09-29-errata.md)

这是另一篇论文的音频水印评测框架，不是本论文的复现。公开勘误说明原实验曾意外执行两次 MP3 编码，发布代码与论文结果因此不同，另有 DAC 相关问题。

对当前项目的用途：审计实际攻击是否等于配置参数，尤其编码次数、码率、采样率、长度和限幅。不能把该勘误当作目标论文也有同类错误的证据；不需要为此引入整套深度学习基准。

## 4. FMA 官方资料：补数据时避免时长不匹配

[FMA 官方仓库](https://github.com/mdeff/fma)提供 track ID、曲风和元数据。small/medium/large 都是 30 秒片段，full 才提供未裁短曲目。因此不能循环或拼接 30 秒片段来冒充论文 60/120 秒真实音乐条件。

目标论文的 FMA 50 片段是深度学习方法对比部分；仅凭正文不能认定表 I 的 24 个条目也来自同一清单。需向作者索取曲目/片段信息；获取不到时构建明确标注的替代数据集，保存来源、起止时间、原始格式、通道处理和文件哈希。暂不下载大型数据包。

## 5. 向作者询问最小可验证信息

[通讯作者陈喆的大连理工大学主页](https://faculty.dlut.edu.cn/chenzhe/zh_CN/index.htm)可核对单位。目标论文首页公开邮箱为 lidonghan@mail.dlut.edu.cn、zhechen@dlut.edu.cn。邮箱取自本地论文，不是解码网页联系方式所得。本轮没有联系作者。

建议优先询问这些具体问题，而不是只问能否提供全部代码：

1. 式（16）运行代码是求和还是均值，是否有未写明的归一化？
2. 式（13）–（14）的 DCT 下标如何定义，端点及 MATLAB/Python 下标如何处理？
3. 式（17）–（18）是否严格先 round 再偏移，零值和负目标奇异值怎样处理？
4. Algorithm 2 的残差是否包含正文式（28）的 1/Gamma？
5. PSM/TSM 使用什么工具、版本及参数，百分比表示时长还是速率变化？JIT/CRP 如何删除样本？
6. 能否提供表 I 曲目和片段清单、FMA 50 个 track ID，以及通道与幅度处理规则？
7. 即使无法共享代码，能否共享一段原音、固定水印、含水印音频、攻击后音频，以及 Gamma、频段下标、估计 L 和 BER？

最后一项可以形成逐阶段数值参照，比只拿到一个平均 BER 更有助于定位差异。

## 建议推进顺序

1. 准备作者核对问题和一个最小数值案例。
2. 审核、适配 FSVC，建立独立外部基线。
3. 固定当前算法，补 WSOLA/相位锁定/HPSS 攻击对照。
4. 固定数据与版本后，复跑论文对应实验并记录成功与失败。

本轮没有修改核心算法，没有声称外部资料已解决求和/均值、频段下标或量化规则争议。
