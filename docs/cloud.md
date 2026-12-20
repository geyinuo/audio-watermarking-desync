# 华为云部署与验收｜音频水印演示

此说明适用于用 package_demo.py 生成的压缩包。包内已有课程网页、合成样例、Python 服务和 Dockerfile。服务器无需 Node、MATLAB、训练数据或 GPU。建议用具备 Docker 的 x86_64 Linux 主机，并确保构建时可下载基础镜像、Debian 软件包和 Python 依赖。包内不含离线研究数据，按交接时提供的版本和校验值确认实际部署内容。

## 服务器端

把 zip 上传到服务器，在一个新建的空目录中解压。以下命令在解压后的 Dockerfile 所在目录执行。先核对文件，再构建。已有同名容器或端口占用时先检查，不要覆盖正在使用的服务。

~~~bash
sha256sum -c SHA256SUMS
docker build -t qim-demo:trial .
docker run -d --name qim-trial --restart unless-stopped -p 127.0.0.1:8765:8765 qim-demo:trial
docker logs --tail 30 qim-trial
curl -fsS http://127.0.0.1:8765/health
~~~

等服务启动后，健康接口应返回 status 为 ok、method 为 qim_desync。用 docker ps 查看健康状态。若未就绪，稍等几秒后重试，检查 docker logs qim-trial。暂停演示用 docker stop qim-trial，恢复用 docker start qim-trial。

健康检查通过后，在服务器执行以下命令。脚本从网页获取六个预设，实际上传音乐、下载 WAV、图片和报告，再用下载的含水印音乐单独提取。看到 PASS 后保存输出并继续浏览器验收。脚本只检查样例功能，不能证明论文性能达标。

~~~bash
docker exec qim-trial python verify_demo.py
~~~

## 演示电脑端

在 PowerShell 中把下面的用户名与服务器地址换成实际值，保持终端打开。本地 8765 端口需空闲，先关闭本地演示服务。服务器采用非默认 SSH 端口时，加上实际的 -p 参数。

~~~powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 用户名@服务器地址
~~~

浏览器打开 [水印工作区](http://127.0.0.1:8765/#/methods/qim_desync)。此时网页和算法都在云端，SSH 仅转发流量。按 Ctrl+C 断开转发，云端容器仍运行。该方式适合屏幕共享演示，外部人员无法直接用此本机链接访问。未配置登录和限流，请勿直接开放 8765。若需公开访问，另行配置有访问控制的 HTTPS 反向代理，并用 --public-url 指定对外站点根地址。

## 一分钟验收

1. 0–10 秒，打开“白噪声对照”，试听原始和加噪音频。
2. 10–25 秒，点“用样例试一试”，确认 30 bps、k=0.23、15 dB 白噪声，点“开始处理”。
3. 25–45 秒，讲解同一音频的默认和补偿误码率，色条每页最多展示 96 位，统计使用全部 180 位。
4. 45–60 秒，试听或下载含水印 WAV，指出结果图与 JSON 报告。数值以本次运行为准。

正式演示前还要检查正常样例 180 位无误码、下载后重新上传可单独提取、裁剪样例能标出缺失位。样例页签只改变预览，换场景后需重新点“用样例试一试”。保存云端容器状态、网页实际运行结果和备用录屏。不要把登录凭据、私钥或原始音乐放进仓库。结果保存在内存中，最长 15 分钟，重启或达到容量上限会提前失效。
