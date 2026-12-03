# B部分阶段验收与对接清单（2026-12-03）

## 已交付的能力

- AM、AWGN、LPF、MF、RS、RQ、MP3、PSM、TSM、CRP、JIT；另有理想重采样模型。
- BER、标准全局SNR、外部McGill PEAQ/ODG；相关系数、缩放绝对误差及诊断文件读取工具。
- 音乐预处理、批次参数组合、失败日志、重复种子、汇总、图表与质量/鲁棒性对照。
- PEAQ原始工具复制适配、结果日志/文件校验与已知失真对照。
- 25项unittest通过。构造数据测试仅验收工具行为，不代替真实实验。

## 数据与实验范围

仅一首Kaleidoscope的20–30秒片段，原始MP3；不是完整六乐种×四时长。
音乐首轮3次、探索18次、论文强度设置12次、本轮表III设置6次；质量网格6组但仅seed42。
参考music_results.md、paper_settings_results.md、quality_results.md；原始CSV/日志/图在被忽略的results目录。
复现结论：无攻击闭环通过；默认强度下部分变调搜索有效；低强度与高嵌入率存在显著差距。

## 本轮补齐的JIT/裁剪结果

k=0.23，每组seed42/43/44；均无攻击BER=0。

|bps|攻击|操作|固定BER|搜索BER|
|---:|---|---|---:|---:|
|30|JIT|{"interval": 100}|0.333%|0.111%|
|30|CRP|{"fraction": 0.1, "random_position": true}|46.000%|46.000%|
|40|JIT|{"interval": 100}|0.000%|0.000%|
|40|CRP|{"fraction": 0.1, "random_position": true}|49.417%|49.417%|

表III的1/100和10%已核对。删除/插入选择、裁剪位置布局未完整交代，当前明确采用逐块随机删点与随机连续片段删除。
因此仅比例对齐，不用单音乐结果与论文跨乐种平均作直接数值胜负比较。

## 需要A确认的最小接口

保持embed/extract既有签名可用即可。另由A导出NPZ：
- reference_features：嵌水印后未攻击音频逐帧特征。
- fixed_features、searched_features：同一受攻击音频的逐帧特征，顺序和参考一一对应。
- true_factor、estimated_factor：标量；TSM的速度比不直接等于频段缩放，请共同确认期望的真实缩放定义。
B已有evaluate_diagnostics接收端，采用Pearson作为候选指标；论文相关性具体定义需双方确认。
B不复制DCT/SVD/搜索逻辑，不修改core或config。

## 需要共同排查的复现差距

k=0.15的真实librosa变调结果明显高于论文预期。请A核对公式、分帧及边界处理；B负责保留攻击实现和输入参数，双方比较诊断值。
参考论文设置结果文档；不得通过只保留好参数替代问题分析。

## 尚需外部条件或范围决定

- 素材：补齐六乐种及10/30/60/120秒，需要双方确定来源与共享数据；现有批量工具已支持列出多音频。
- 外部基线：分工仅写baseline未指定方法，需共同确定比较对象及是否由B实现。固定频段消融已经有，但不是复现外部论文算法。
- JIT精确定义与CRP布局：需要作者实现或共同确定实验约定，目前约定和随机种子均明确记录。
- ODG：已获得同源工具结果，但未经标准一致性认证，单种子结果不称多种子平均。

## 当前可交接状态

B工具链已有可运行阶段成果；剩余重点不再是重复增加工具，而是A的诊断对接、核心差距排查、数据集与基线范围确认。
这些条件未满足前，不能宣称整篇论文复现成功。后续可直接用已有命令运行新数据和A导出的诊断文件。

## 复跑入口

详见tooling.md。基础实验：python -m experiments.run_experiments --wav data/shared_kaleidoscope_10s.wav --k 0.23 --bps 30 --desync --table3 --output results/new_trial.csv
批量执行：experiments.batch；批量图表：experiments.analyze_batch；ODG：experiments.evaluate_quality / quality_batch；对照：experiments.report_tradeoff。
执行python -m unittest discover -s tests -p "test_*.py"验证工具。