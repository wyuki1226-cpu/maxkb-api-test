# MaxKB 本地联调配置

本文记录 2026-12-12 完成 20 条业务回归时使用的配置。现有环境可继续使用；以下部署命令供新环境复现时参考。

## 1. MaxKB 实例

验证版本为 `registry.fit2cloud.com/maxkb/maxkb:v2.5.0`，容器名为 `maxkb-study`。新环境的示例命令：

```powershell
docker run -d --name maxkb-study --restart unless-stopped -p 127.0.0.1:8080:8080 --mount type=volume,source=maxkb-study-v250-data,target=/opt/maxkb registry.fit2cloud.com/maxkb/maxkb:v2.5.0
```

浏览器地址为 `http://127.0.0.1:8080`。按页面流程设置管理员密码，配置支持工具调用的聊天模型和向量模型。本次向量模型为 `maxkb-embedding`。

`practice/database_reader.py` 使用 `docker exec` 在该容器中读取数据库配置，并建立只读连接。数据库端口保持在容器内。

## 2. 知识库与智能体

1. 创建名称为 `售后知识库-学习` 的知识库，上传 `testdata/warranty_v1.md`，完成向量化并启用文档。
2. 创建简易配置智能体 `售后助手-学习`，选择聊天模型，关联上述知识库。
3. 系统提示词使用 [assistant-system-prompt.txt](assistant-system-prompt.txt)。
4. 用户提示词使用 [user-prompt-template.txt](user-prompt-template.txt)。
5. 历史对话轮数设置为 3，开启问题优化，提示词使用 [question-optimization-prompt.txt](question-optimization-prompt.txt)。
6. 知识库设置使用相似度 0.6、引用分段数 TOP 3、最多引用 5000 字符、向量检索；无引用分段时继续向模型提问。

这些文本文件从本次已验证的智能体配置中导出。模型凭据在 MaxKB 的模型管理页面配置。

## 3. Docker 工单服务

在项目根目录按 [工单服务说明](../mock_server/README.md) 创建 `maxkb-study-tools` 网络，将 MaxKB 接入，再启动：

```powershell
docker compose -f compose.mock.yaml up --build -d
```

- 浏览器：`http://127.0.0.1:9002/tickets/TK-1001`
- 工具运行环境：`http://ticket-mock:9001/tickets/TK-1001`

Docker 服务通过 `TICKET_TIMEOUT_SECONDS=3` 模拟慢响应；本地框架测试默认值为 0.4 秒。

## 4. 工单工具

在 MaxKB 工具页面创建自定义工具：

| 字段 | 内容 |
|---|---|
| 名称 | 工单查询-学习 |
| 描述 | 根据用户明确提供的工单号查询售后维修状态。缺少工单号时先询问，不要猜测工单号。 |
| 启动参数 | 无 |
| 输入参数 | `ticket_id`，string，必填，来源 reference |
| Python 内容 | [tool_scripts/query_ticket.py](../tool_scripts/query_ticket.py) |

代码文件是本次在 MaxKB 中实际使用的工具代码快照。将文件内容粘贴到工具编辑器，使用 `TK-1001` 调试，创建并启用工具。

在智能体的“技能 → 工具”中选中该工具，开启“输出执行过程”。测试从该执行过程中提取函数名、输入参数和返回值，再单独检查最终回答。

工具的 `timeout=(2, 2)` 分别设置连接和读取超时。`TK-TIMEOUT` 在 Docker 服务中延迟 3 秒，因此触发读取超时分支。

## 5. 本机测试数据

修改 `practice/knowledge_cases.yaml` 中的：

- `chat.application_id`：当前智能体 ID，可从管理端 `.../application/{id}/open` 请求 URL 获取。
- `knowledge_template.embedding_model_id`：当前向量模型 ID。

该文件中的现有 UUID 对应作者的验证实例。知识库管理、对话接口使用 `localhost:8080` 和 `default` 工作空间。

运行测试时，`practice/conftest.py` 在本机终端获取用户名和密码，登录后在当前进程中复用 Token。此套件使用管理端调试会话；初始应用端/API Key 模板在 `tests/test_live.py`，两者配置入口不同。

完整回归、单条执行和复用已有结果查看报告的命令见项目 [README](../README.md)。
