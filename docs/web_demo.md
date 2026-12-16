# 本机演示与华为云部署准备

本机已在 Windows、Python 3.12、Node 24 上完成浏览器验证。当前未在华为云开通资源或发布服务。

## 演示顺序

1. 进入 [工作区](http://127.0.0.1:8765/#/methods/qim_desync)，载入六秒旋律。默认每秒 30 位，共 180 位。运行后应读错 0 位。
2. 点击下载含水印 WAV，清空本页，上传下载文件，切换单独提取。提取报告的 extracted 应与上次报告的 reference 一致。未给参考值时，报告不计算误码率。没有水印的音频也可能读出比特。
3. 上传真实音频，选择嵌入并验证、音高上移 10%。试听两个结果，下载 PNG 查看错误分布。红色为读错的比特。报告列出处理前误码率 clean_ber、处理后误码率 ber、估计缩放因子 estimated_factor。
4. 变速或裁剪后重新上传测试版 WAV 时，需手动填写原位数 n_bits 或提供参考比特串。图中 SNR 衡量嵌入造成的变化，和 ODG、误码率是不同指标。

## 接口和清理

POST /process 使用 multipart/form-data。method_id 固定为 qim_desync，audio 为单个 WAV、FLAC 或 MP3，parameters 为 JSON 字符串。示例：

```powershell
curl.exe -F "method_id=qim_desync" -F "audio=@data/shared_kaleidoscope_10s.wav" -F "parameters={}" http://127.0.0.1:8765/process
```

支持 0.5–200 秒，8–96 kHz，单或双声道，最大 25 MiB，解码后转单声道 44.1 kHz。自定义长度上限为 8000 位且每帧至少 128 个样本，过短的音频会被拒绝。输出为 PCM16。超出幅度范围时整体衰减，报告记录 output_gain，处理后的音频另记 attack_gain。验证重新读取输出字节。

参数 mode 为 embed 或 extract，watermark 为二进制字符串，bit_count 默认 0。未指定长度时优先取字符串长度，其次按 bps 字符串 30 或 40 和音频长度计算。strength 在 0.10–0.60 范围，scramble 为布尔值，attack 可选 none、tempo、pitch、noise、crop。种子固定为 42，置乱与异或只用于论文实验。报告含比特内容，不应用于机密信息。

服务不建立音频档案。上传可能由 HTTP 框架临时缓冲到磁盘。任务结果通过随机 URL 读取，保存在单进程内存中，不超过 15 分钟、64 组或 128 MiB。超过限制时优先回收旧任务。链接持有者可读取文件。取消浏览器等待不会停止已开始的计算。停止进程后内存结果失效。首次变调或变速可能因加载音频依赖较慢。

## 华为云 CPU 主机运行方案

在受控的 Linux 主机准备 Docker BuildKit 和两个项目，先按前端 README 构建 dist。以下命令在后端目录执行，前端位于同级目录。镜像仅复制服务所需代码、依赖与构建产物。音乐、实验结果和密钥不进入镜像。

```bash
docker buildx build --load --build-context frontend=../algorithm_research_frontend/dist -t qim-demo:local .
docker run -d --name qim-demo -p 127.0.0.1:8765:8765 qim-demo:local
curl -fsS http://127.0.0.1:8765/health
```

私有演示可通过 SSH 本地端口转发到主机 127.0.0.1:8765。若本机同端口有服务，请先停止它。公开演示应使用已配置访问控制、限流与 TLS 的反向代理，转发整个站点到 127.0.0.1:8765。创建容器时在镜像名后追加 `--public-url https://实际域名`，站点必须位于域名根路径。代理允许 26 MiB 请求体并预留足够的处理时间。仅暴露代理，不直接开放 8765。服务会向内置前端提供对应域名的接口地址。切勿使用多进程轮询分配请求，否则内存结果可能无法下载。

上线后用同一域名检查健康接口、样例嵌入、重新提取、音频播放与文件下载。当前开发机没有 Docker 命令，镜像构建与云端实测尚未完成。
