# 本地工单服务

`app.py` 提供虚构的工单数据，供接口自动化和 MaxKB 工具联调使用。

## MaxKB 工具联调

MaxKB v2.5.0 默认禁止工具沙箱访问 `host.docker.internal`。本项目将工单服务部署到独立容器，通过 Docker 网络连接 MaxKB，使用原有沙箱配置。

在项目根目录首次执行：

```powershell
docker network create maxkb-study-tools
docker network connect --gw-priority -1 maxkb-study-tools maxkb-study
docker compose -f compose.mock.yaml up --build -d
```

网络已存在或 MaxKB 已连接时，跳过对应的创建或连接命令。若重新创建了 MaxKB 容器，需要重新连接该网络。`--gw-priority -1` 保留原有网络作为默认出口。

- Windows 浏览器：`http://127.0.0.1:9002/tickets/TK-1001`
- MaxKB 工具：`http://ticket-mock:9001/tickets/TK-1001`

两个地址指向同一个容器服务。仅将浏览器端口发布到本机回环地址。

查看日志：

```powershell
docker compose -f compose.mock.yaml logs --tail=30 ticket-mock
```

停止工单容器：

```powershell
docker compose -f compose.mock.yaml down
```

这个命令不停止 `maxkb-study`。测试工单数据见 `app.py`。

## 单独运行 Windows 服务

```powershell
.\.venv\Scripts\python.exe -m mock_server.app
```

此时浏览器使用 `http://127.0.0.1:9001`。这是另一个独立服务进程；MaxKB 工具联调使用上述 Docker 服务。
