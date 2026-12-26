# 抗变速与变调的音频水印

复现 Donghan Li、Zhe Chen、Fuliang Yin 的 [Audio Watermarking Scheme Based on Improved QIM and Residual-Guided Scaling Factor Against Desynchronization Attacks](https://doi.org/10.1109/TASLPRO.2025.3622940)（2025）。方法使用 DCT 频带范数、量化索引调制和残差搜索，无需训练、模型权重或 GPU。

当前版本可嵌入、提取和测试音频水印，已接入课程前端。论文中的鲁棒性数值尚未全面复现。网页保留默认解码成绩，白噪声、变调、变速、连续裁剪及组合测试另显示同一音频的实验方案对照，见[演示说明](docs/web_demo.md)。

[组内交接与核心文件变动（12 月 16 日）](docs/handoff_20261216.md)

## 课程验收 · 从 GitHub 下载到运行

**模型权重与网盘链接：无需下载。** 本项目用离散余弦变换和量化规则直接计算水印，无需加载任何训练参数。仓库内的 `site/` 已包含课程前端和合成测试音频，演示只需 CPU 和 Python。完整研究数据集仅用于离线论文实验。

在 GitHub 选择 **Code → Download ZIP** 并解压，或用 Git 克隆。进入含 `requirements-web.txt` 的目录，使用 Python 3.11 创建环境。首次安装需要联网。Windows PowerShell 执行：

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.\.venv\Scripts\python.exe -m webapp --frontend site
```

macOS / Linux 执行：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-web.txt
.venv/bin/python -m webapp --frontend site
```

保持终端运行，打开 [水印工作区](http://127.0.0.1:8765/#/methods/qim_desync)。选择“正常提取”，加载样例并开始处理，确认 180 位全部读对。下载含水印 WAV 后可用“单独提取”重新上传验证。按 Ctrl+C 停止服务。

**自动验收**：在同一目录打开第二个终端，Windows 运行 `.\.venv\Scripts\python.exe verify_demo.py`，macOS / Linux 运行 `.venv/bin/python verify_demo.py`。脚本通过 HTTP 测试六个预设、下载结果和 WAV 回读。成功时输出 `Clean and re-upload: 180/180 correct` 和 `PASS`。

如果端口被占用，在启动和验收命令末尾都加上 `--port 8766`，浏览器也使用 8766。若页面打不开，先检查 [健康接口](http://127.0.0.1:8765/health) 和终端报错，确认启动时带有 `--frontend site`。

## 一分钟看效果

选择一个样例页签，再点“用样例试一试”载入音频和对应参数，最后点“开始处理”。仅切换页签只会切换预览。建议验收时选择白噪声对照。

| 六秒旋律，180 位 | 默认提取 | 实验对照 |
|---|---:|---|
| 正常提取 | 0 位错误 | 可下载 WAV 重新提取 |
| 白噪声 15 dB | 97 位错误 | 补偿后 0 位错误 |
| 单段裁剪 10% | 88 位错误 | 已知原长度，对齐并补零计分后 10 位错误，19 位缺失 |

以上是本机样例实测，仅代表这一段合成旋律。结果卡按全部位数计分，色条可翻页，每页最多 96 位，灰色表示缺失。没有参考水印时不计算误码率。完整比特串可在 report.json 中查看。多段裁剪和 8 位导出实验仅供离线研究，未纳入网页默认流程。

## 前端源码与部署

仓库随附的 `site/` 来自[课程前端 0.2.1](https://github.com/geyinuo/algorithm_research_frontend/tree/83c134d)，包含六个演示预设。课程项目已在华为云部署前端并开展正常提取、白噪声和裁剪测试。[实验记录](docs/partner_20261220/README.md) · [第二轮结果与限制](docs/partner_20261220/round2.md) · [云端操作指南](docs/cloud.md)。

如需修改课程前端或重新制作云端部署包，使用 Node.js 24 和 pnpm 11，在项目根目录运行：

```powershell
git clone -b feature/qim-watermark https://github.com/geyinuo/algorithm_research_frontend.git ../algorithm_research_frontend
git -C ../algorithm_research_frontend checkout 83c134d
Push-Location ../algorithm_research_frontend
pnpm install --frozen-lockfile
pnpm test
pnpm run build
Pop-Location
.\.venv\Scripts\python.exe package_demo.py ../algorithm_research_frontend ../qim-cloud-trial.zip
```

压缩包自带已构建的网页、服务代码、Dockerfile、依赖清单、文件校验值和服务器说明。无需上传原始音乐或整份 Git 仓库。服务器首次构建需要联网。解压后按包内 README 启动容器，执行 `docker exec qim-trial python verify_demo.py` 验证六个样例和下载重传。

仅启动接口可执行 `python -m webapp`。联调与云端部署说明见[运行指南](docs/web_demo.md)。

## 复现实验

在项目根目录激活上面创建的虚拟环境，或将以下 `python` 替换为该环境中的解释器路径。

```powershell
python -m unittest discover -s tests
python -m experiments.run_experiments --wav site/samples/qim_desync/input.wav --bps 30 --k 0.23 --encrypt --desync --table3 --output results/run.csv
```

第二条命令使用仓库自带的 6 秒样例检查实验流程，可替换为自己的 44.1 kHz WAV。正式对照需要匹配数据来源和时长。音乐和实验大文件留在本地。

|内容|入口|
|---|---|
|项目计划与分工|[复现计划](复现计划与分工.md)|
|实验日两线计划|[两线实验计划](复现实验日两线计划_20261219.md)|
|本轮优化结果|[搜索/对齐优化](docs/native_optimization_20261220.md)|
|结果汇总证据|[结果汇总 CSV](docs/results_summary/README.md)|
|公式解释与实现差异|[实现核对](docs/implementation_audit_20261214.md)、[频段与量化对照](docs/paper_choices_20261215.md)|
|默认方法的实验|[表 II](docs/table2_results.md)、[表 III 对照](docs/paper_choices_20261215.md)、[音质与误码率](docs/strength_comparison.md)|
|跨曲目验证|[连续裁剪与组合转码](docs/combined.md)、[随机水印定位优化](docs/balance.md)、[变速分帧对照](docs/alignment.md)、[定位改进与局限](docs/location.md)、[六首新曲目的结果与复跑方法](docs/holdout.md)|
|扩展方案与局限|[二次压缩与窄带传输](docs/delivery_robustness.md)、[强噪声](docs/noise_compensation.md)、[连续裁剪](docs/crop_recovery.md)、[变调变速](docs/temporal_comparison.md)、[弱频段对照](docs/weak_band.md)|
|实验工具与报告|[工具用法](docs/tooling.md)、[报告素材](docs/b_report_material.md)|

核心算法位于 core，攻击和指标分别位于 attacks、metrics。experiments 提供批量实验和图表，webapp 提供同步 HTTP 服务。MP3 压缩实验需 FFmpeg，Rubber Band 对照需带该滤镜的版本，客观音质测量另需 MATLAB 和 McGill PQevalAudio。网页不依赖 MATLAB。
