# 第N048组-抗变速与变调的音频水印

[课程前端源码](https://github.com/geyinuo/algorithm_research_frontend/tree/feature/qim-watermark) · [水印算法](core/) · [网页接口](webapp/) · [多时长实验](docs/reproduction_20261221/README.md) · [部署说明](docs/cloud.md)

给一段 6 秒的旋律嵌入 180 位水印，保存成 WAV 后可以完整读回。升调 10% 后，默认方法读错 55 位，校正后读错 15 位。网页上可以试听两段音频，逐位对照提取结果。

| 成员 | GitHub | 分工 |
| --- | --- | --- |
| 葛伊诺 | [@geyinuo](https://github.com/geyinuo) | 复现水印嵌入和提取算法，改进变速分帧、尾部对齐和变调搜索，部署华为云前端并测试 |
| 李婧瑄 | [@ljx123152](https://github.com/ljx123152) | 实现攻击模拟和批量评测，验证噪声补偿、剪辑对齐和音质，负责前端接入、可视化与部署打包 |

原论文为 Donghan Li、Zhe Chen 和 Fuliang Yin 的 [Audio Watermarking Scheme Based on Improved QIM and Residual-Guided Scaling Factor Against Desynchronization Attacks](https://doi.org/10.1109/TASLPRO.2025.3622940)（2025）。论文代码未公开，我们用 Python 实现了改进 QIM 和残差搜索，作为后续对照实验的基线。

## 本地运行

在本页选择 **Code → Download ZIP**，解压后即可安装。网页和样例已放在 [site/](site/) 中，方法 ID 为 `qim_desync`。演示只需 Python 和 CPU，无需训练或下载模型权重。

我们在 Windows 上使用 Python 3.12。用 PowerShell 进入含 `requirements-web.txt` 的目录。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv\Scripts\python.exe -m webapp --frontend site
```

macOS 或 Linux 使用以下命令。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-web.txt
.venv/bin/python -m webapp --frontend site
```

打开[音频水印工作区](http://127.0.0.1:8765/#/methods/qim_desync)。网页和 `POST /process` 共用端口 8765，按 Ctrl+C 停止服务。

### 第一次提取

1. 选“正常提取”，点“用样例试一试”，再点“开始处理”。默认每秒嵌入 30 位，强度为 0.23，开启置乱。结果应为 0 / 180 位错误。
2. 点“用含水印 WAV 再次提取”，再点“开始处理”，检查保存后的水印能否完整读回。
3. 选“升调 10%”，重新点“用样例试一试”载入参数，再开始处理。对照同一段音频上两种方法的错误位置。

另开终端，在同一目录运行 `.\.venv\Scripts\python.exe verify_demo.py`（macOS / Linux 用 `.venv/bin/python verify_demo.py`）。六个样例和 WAV 回读均通过时，终端显示 `PASS`。

## 样例与实测结果

华为云前端已测试正常提取、白噪声和单段裁剪。下表的六组结果来自本地 0.2.1 版。

六个样例使用本组生成的同一段 [原始旋律](site/samples/qim_desync/input.wav)，嵌入强度为 0.23，开启置乱。可查看 [含水印 WAV](site/samples/qim_desync/watermarked.wav)、[提取图](site/samples/qim_desync/bits.png) 和 [完整报告](site/samples/qim_desync/report.json)。

| 本地样例（每次 180 位） | 默认读错位数 | 校正后读错位数 |
|---|---:|---:|
| 正常提取 | 0 | — |
| [升调 10%](site/samples/qim_desync/pitch.wav) | 55 | 15 |
| [加速 10%](site/samples/qim_desync/tempo.wav) | 30 | 28 |
| [白噪声 15 dB](site/samples/qim_desync/noise.wav) | 97 | 0 |
| [连续裁剪 10%](site/samples/qim_desync/crop.wav) | 88 | 10 |
| [转码、加速、加噪](site/samples/qim_desync/cascade.wav) | 53 | 48 |

裁剪后，按原长对齐的 161 位全部读对，灰色标出的 19 位已缺失。缺失位补零后按全长计分，读错 10 位。

## 换用自己的音频

上传一个 WAV、MP3 或 FLAC 文件，时长 0.5–200 秒，大小不超过 25 MiB，采样率 8–96 kHz，支持单声道和双声道。程序统一转为 44.1 kHz 单声道，输出 PCM16 WAV。峰值过高时会衰减并在报告中记录增益。

|参数|默认|说明|
|---|---|---|
|mode|embed|嵌入并验证，或选 extract 单独提取|
|watermark|空|0 和 1 组成的字符串。留空时嵌入采用固定种子 42 生成水印，单独提取不做匹配判断|
|bps|30|自动确定水印位数时每秒 30 或 40 位|
|bit_count|0|0 表示取文本长度或按速率计算。最高 8000 位，每位至少 128 个采样点|
|strength|0.23|量化强度 0.10–0.60。提取必须保持相同设置|
|scramble|开启|置乱与异或。提取时保持相同设置|
|attack|none|嵌入后可选加速 10%、升调 10%、15 dB 白噪声、随机连续删除 10% 或组合测试（MP3 转 AAC 后加速并加噪）。切换单独提取后自动关闭测试|

单独提取时沿用嵌入参数。变速或裁剪后填入原始水印位数。提供参考水印后，页面才会计算误码率。

结果区可下载含水印 WAV、处理后的音频、逐位对照图、CSV 和 JSON。取消等待后，服务端会继续计算。结果暂存于内存，最长保留 15 分钟，达到 64 组或 128 MiB 时优先清理旧结果。

## 离线实验结果

嵌入时，我们用低频 DCT 系数的范数计算量化步长，在中频写入水印。变速后，固定帧长的取整误差会逐帧累积。我们先扣除没有嵌入水印的尾段，再逐帧计算边界。变调后，接收端联合估计频带和量化步长，再校正局部帧偏移。

[多时长实验](docs/reproduction_20261221/README.md)使用六首 FMA 录音，每档速率各三首。每首截取 10、30、60、120 秒，由 MATLAB 生成变速和变调音频。提取时已知干扰类型和嵌入参数。

| 40 bps 平均误码率 | 本组基线 | 改进后 | 论文表 III 参考值 |
| --- | ---: | ---: | ---: |
| 变速 | 25.27% | 9.92% | 1.99% |
| 变调 | 10.72% | 8.24% | 3.22% |

两项误码率仍高于论文参考值。降低嵌入强度能改善音质，但受干扰后读错的位数也随之增加。

在 15 dB 白噪声下，开启高频估噪补偿后，平均误码率从 20.49% 降至 0.07%。144 对测试中有 102 对改善，42 对持平。详细数据见[噪声与两段剪辑](docs/partner_20261220/round2.md)、[八首音乐的组合转码测试](docs/combined.md) 和 [接收端复验](docs/receiver_tasks_20261220/README.md)。

## 前端源码与部署

随仓库发布的网页由[课程前端 83c134d](https://github.com/geyinuo/algorithm_research_frontend/tree/83c134d6594f2fcba21b488921e83fd88a146996) 构建。部署包的 Docker 命令见[华为云部署说明](docs/cloud.md)。

重新构建演示版需要 Node.js 24 和 npm 11。以下命令从算法仓库根目录运行，假定同级目录尚未克隆前端。

```powershell
git clone -b feature/qim-watermark https://github.com/geyinuo/algorithm_research_frontend.git ../algorithm_research_frontend
git -C ../algorithm_research_frontend checkout 83c134d
Push-Location ../algorithm_research_frontend
npm install
npm test
npm run build
Pop-Location
.\.venv\Scripts\python.exe package_demo.py ../algorithm_research_frontend ../qim-cloud-trial.zip
```

压缩包自带已构建的网页、服务代码、Dockerfile、依赖清单、文件校验值和服务器说明。无需上传原始音乐或整份 Git 仓库。服务器首次构建需要联网。解压后按包内 README 启动容器，执行 `docker exec qim-trial python verify_demo.py` 验证六个样例和下载重传。

只启动接口时，在虚拟环境中执行 `python -m webapp`。联调与云端部署说明见[运行指南](docs/web_demo.md)。

## 复现实验

在项目根目录激活上面创建的虚拟环境，或将以下 `python` 替换为该环境中的解释器路径。

```powershell
python -m unittest discover -s tests
python -m experiments.run_experiments --wav site/samples/qim_desync/input.wav --bps 30 --k 0.23 --encrypt --desync --table3 --output results/run.csv
```

第二条命令用 6 秒样例生成 `results/run.csv`。换曲目时，将 `--wav` 指向自己的 44.1 kHz WAV 文件。

|内容|入口|
|---|---|
|搜索与对齐|[搜索/对齐优化](docs/native_optimization_20261220.md)|
|实验数据|[结果汇总 CSV](docs/results_summary/README.md)|
|公式解释与实现差异|[实现核对](docs/implementation_audit_20261214.md)、[频段与量化对照](docs/paper_choices_20261215.md)|
|默认方法的实验|[表 II](docs/table2_results.md)、[表 III 对照](docs/paper_choices_20261215.md)、[音质与误码率](docs/strength_comparison.md)|
|跨曲目验证|[连续裁剪与组合转码](docs/combined.md)、[随机水印定位优化](docs/balance.md)、[变速分帧对照](docs/alignment.md)、[定位改进与局限](docs/location.md)、[六首新曲目的结果与复跑方法](docs/holdout.md)|
|扩展方案与局限|[二次压缩与窄带传输](docs/delivery_robustness.md)、[强噪声](docs/noise_compensation.md)、[连续裁剪](docs/crop_recovery.md)、[变调变速](docs/temporal_comparison.md)、[弱频段对照](docs/weak_band.md)|
|实验工具|[批量运行与结果汇总](docs/tooling.md)|

核心算法位于 core，攻击和指标分别位于 attacks、metrics。experiments 提供批量实验和图表，webapp 提供同步 HTTP 服务。MP3 压缩实验需 FFmpeg，Rubber Band 对照需带该滤镜的版本，客观音质测量另需 MATLAB 和 McGill PQevalAudio。网页不依赖 MATLAB。
