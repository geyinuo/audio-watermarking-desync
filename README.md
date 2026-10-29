# Audio Watermarking Against Desynchronization Attacks — 复现

复现论文 *Audio Watermarking Scheme Based on Improved QIM and Residual-Guided Scaling Factor Against Desynchronization Attacks*（Donghan Li, Zhe Chen, Fuliang Yin, IEEE/ACM TASLP, vol. 33, 2025）。

分工与三阶段计划见 [复现计划与分工.md](复现计划与分工.md)。

## 环境

- Python 3.10+，依赖：`numpy` `scipy` `librosa` `soundfile` `pydub` `matplotlib`
- `ffmpeg`（MP3 攻击需要）

## 快速开始

```bash
# 安装依赖
pip install numpy scipy librosa soundfile pydub matplotlib

# 跑通最小闭环（Phase 1 目标）
python main.py
```

## 目录结构

```
core/        # 算法核心（嵌入/提取/残差搜索/加密）
attacks/     # 攻击库
metrics/     # 指标库（BER/SNR/ODG）
experiments/ # 实验脚本与画图
data/        # 测试音频（不入库）
results/     # 输出表/图（不入库）
```
