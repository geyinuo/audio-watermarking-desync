# 抗变速与变调的音频水印

复现 Donghan Li、Zhe Chen、Fuliang Yin 的 [Audio Watermarking Scheme Based on Improved QIM and Residual-Guided Scaling Factor Against Desynchronization Attacks](https://doi.org/10.1109/TASLPRO.2025.3622940)（2025）。方法使用 DCT 频带范数、量化索引调制和残差搜索，无需训练、模型权重或 GPU。

当前版本可嵌入、提取和测试音频水印，已接入课程前端。论文中的鲁棒性数值尚未全面复现。网页保留默认解码成绩，白噪声、变调、变速、连续裁剪及组合测试另显示同一音频的实验方案对照，见[演示说明](docs/web_demo.md)。

[组内交接与核心文件变动（12 月 16 日）](docs/handoff_20261216.md)

## 一分钟看效果

选择一个样例页签，再点“用样例试一试”载入音频和对应参数，最后点“开始处理”。仅切换页签只会切换预览。建议验收时选择白噪声对照。

| 六秒旋律，180 位 | 默认提取 | 实验对照 |
|---|---:|---|
| 正常提取 | 0 位错误 | 可下载 WAV 重新提取 |
| 白噪声 15 dB | 97 位错误 | 补偿后 0 位错误 |
| 单段裁剪 10% | 88 位错误 | 已知原长度，对齐并补零计分后 10 位错误，19 位缺失 |

以上是本机样例实测，仅代表这一段合成旋律。结果卡按全部位数计分，色条可翻页，每页最多 96 位，灰色表示缺失。没有参考水印时不计算误码率。完整比特串可在 report.json 中查看。多段裁剪和 8 位导出实验仅供离线研究，未纳入网页默认流程。

## 版本与交付

使用后端 `tooling` 与前端 [feature/qim-watermark](https://github.com/geyinuo/algorithm_research_frontend/tree/feature/qim-watermark)。[实验记录](docs/partner_20261220/README.md) · [第二轮结果与限制](docs/partner_20261220/round2.md) · [云端操作指南](docs/cloud.md)。

按下文构建前端后，在后端根目录执行以下命令。若前端源码更新，请先重新构建。打包脚本不会覆盖同名文件，每次发布请用新文件名。

```powershell
python package_demo.py ../algorithm_research_frontend ../qim-cloud-trial.zip
```

压缩包自带已构建的网页、服务代码、Dockerfile、依赖清单、文件校验值和服务器说明。无需上传原始音乐或整份 Git 仓库。服务器首次构建需要联网。解压后按包内 README 启动容器，执行 `docker exec qim-trial python verify_demo.py` 验证六个样例和下载重传。当前只完成解压后的本地验证，Docker 及云端仍待实测。

## 本地启动

本机已生成前端 dist 且使用项目本地依赖时，在本仓库 PowerShell 执行：

```powershell
.\start-demo.ps1
```

脚本优先使用本仓库的 .venv，自动查找同级前端仓库和本机原有目录。其他布局可执行 .\start-demo.ps1 -Frontend "前端仓库路径" -Python "Python解释器路径"。

打开 [水印工作区](http://127.0.0.1:8765/#/methods/qim_desync)，点“用样例试一试”，再点“开始处理”。页面会显示水印读取图、含水印 WAV 和 JSON。下载 WAV，清空页面，切换到“单独提取”，上传刚下载的文件。使用相同强度和置乱开关，填入原比特串即可对照。若只想读取，参考水印可留空。按 Ctrl+C 停止服务。

### 从空环境安装

使用 Python 3.12、Node.js 24 和 pnpm 11。以下命令假定 [本组前端](https://github.com/geyinuo/algorithm_research_frontend) 与本仓库位于同一父目录。需要包含 qim_desync 配置的前端版本和含 webapp 的后端版本。若路径不同，请修改 frontend 变量。

```powershell
$frontend = "../algorithm_research_frontend"
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-web.txt
Push-Location $frontend
pnpm install --frozen-lockfile
pnpm test
pnpm run build
Pop-Location
.\.venv\Scripts\python.exe -m webapp --frontend "$frontend/dist"
```

仅启动接口可执行 `python -m webapp`，访问 [健康检查](http://127.0.0.1:8765/health)。在前端开发服务器中可使用配置默认地址。联调与云端部署说明见 [运行指南](docs/web_demo.md)。

## 复现实验

```powershell
python -m unittest discover -s tests
python -m experiments.run_experiments --wav data/shared_kaleidoscope_10s.wav --bps 30 --k 0.23 --encrypt --desync --table3 --output results/run.csv
```

第二条命令需自备 44.1 kHz WAV，可替换为课程前端的 samples/qim_desync/input.wav。正式对照需要匹配数据来源和时长。音乐和实验大文件留在本地。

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
