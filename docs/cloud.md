# 华为云部署与验收｜音频水印演示

以下步骤使用 `package_demo.py` 生成的部署包。包内含网页、样例、Python 服务和 Dockerfile。服务器使用 x86_64 Linux 和 Docker，首次构建需要联网。

## 服务器端

上传部署包并解压，在 Dockerfile 所在目录运行以下命令。

~~~bash
sha256sum -c SHA256SUMS
docker build -t qim-demo:trial .
docker run -d --name qim-trial --restart unless-stopped -p 127.0.0.1:8765:8765 qim-demo:trial
docker logs --tail 30 qim-trial
curl -fsS http://127.0.0.1:8765/health
~~~

等服务启动后，健康接口应返回 status 为 ok、method 为 qim_desync。用 docker ps 查看健康状态。若未就绪，稍等几秒后重试，检查 docker logs qim-trial。暂停演示用 docker stop qim-trial，恢复用 docker start qim-trial。

健康检查通过后，运行以下命令。脚本逐一测试六个预设，下载含水印 WAV 再次提取。全部通过时输出 `PASS`。

~~~bash
docker exec qim-trial python verify_demo.py
~~~

## 演示电脑端

在 PowerShell 中把下面的用户名与服务器地址换成实际值，保持终端打开。本地 8765 端口需空闲，先关闭本地演示服务。服务器采用非默认 SSH 端口时，加上实际的 -p 参数。

~~~powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:8765:127.0.0.1:8765 用户名@服务器地址
~~~

浏览器打开 [水印工作区](http://127.0.0.1:8765/#/methods/qim_desync)。此时网页和算法都在云端，SSH 仅转发流量。按 Ctrl+C 断开转发，云端容器仍运行。该方式适合屏幕共享演示，外部人员无法直接用此本机链接访问。未配置登录和限流，请勿直接开放 8765。若需公开访问，另行配置有访问控制的 HTTPS 反向代理，并用 --public-url 指定对外站点根地址。

## 功能检查

进入工作区后，每次切换样例都要点“用样例试一试”载入音频和参数，再点“开始处理”。

| 样例 | 检查内容 |
| --- | --- |
| 正常提取 | 180 位全部正确。用含水印 WAV 再次提取，确认结果相同。 |
| 白噪声对照 | 在同一份 15 dB 加噪音频上比较默认提取和噪声补偿，查看逐位对照图。 |
| 连续裁剪 | 检查缺失位标记，区分保留位的误码率和全长补零计分。 |

结果保存在服务内存中，最多保留 15 分钟。停止容器或达到容量上限时，下载链接可能提前失效。
