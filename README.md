# 企业售后知识库与工单助手接口自动化测试

[![API tests](https://github.com/wyuki1226-cpu/maxkb-api-test/actions/workflows/tests.yml/badge.svg)](https://github.com/wyuki1226-cpu/maxkb-api-test/actions/workflows/tests.yml)

基于 Python、pytest、Requests 的个人测试开发项目，以 [MaxKB](https://github.com/1Panel-dev/MaxKB) 为被测系统，围绕产品保修政策问答、资料更新、多轮会话与售后工单查询组织测试。

## 当前实现与验证范围

| 能力 | 实现 | 验证状态 |
|---|---|---|
| 分层请求封装、YAML 参数化、JSONPath 提取、Jinja2 变量替换 | `core/engine.py` | 本地通过 |
| 失败后的资源清理、轮询超时、敏感字段脱敏 | `core/engine.py` | 本地通过 |
| SSE 聚合、结束检测、错误及空回答检测 | `core/sse.py` | 合成协议事件测试通过 |
| 工单成功、缺参、不存在、500、HTTP 超时 | Flask Mock + YAML | 本地真实 HTTP 测试通过 |
| MaxKB 文档上传、向量化轮询、停用旧文档、会话问答 | `api/maxkb.py`、`tests/test_live.py` | 已编写；尚未连接真实 MaxKB 验证 |
| PostgreSQL 文档及分段校验 | `core/database.py` | 已编写；需真实测试库验证 |
| 多轮追问、无答案、会话隔离、政策版本更新 | YAML + live tests | 尚未执行真实模型回归 |
| MaxKB 工具调用参数、缺参追问和异常兜底的端到端验证 | 当前仅有外部工单 Mock | 待配置工作流并补充端到端断言 |
| GitHub Actions、Allure 结果及 HTML 归档 | workflow | 以 Actions 最新运行记录为准 |

首次本地验证：**20 passed，4 skipped**。跳过的是未配置真实环境的集成测试。Mock 只模拟外部工单服务，不模拟 MaxKB，也不能据此宣称模型问答或知识检索正确。

## 快速运行（无需模型 API）

Python 3.13。Windows PowerShell：

```powershell
git clone https://github.com/wyuki1226-cpu/maxkb-api-test.git
cd maxkb-api-test
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -m "not live" --alluredir reports/allure-results
```

Linux / macOS：

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pytest -m 'not live' --alluredir reports/allure-results
```

测试自动启动监听随机本地端口的工单 Mock，结束后关闭服务，不需要手动启动。
如需单独调试工单接口：`python -m mock_server.app`，访问 `http://127.0.0.1:9001/tickets/TK-1001`。

在 MaxKB 工具沙箱中联调工单服务时，使用[独立 Docker 工单服务](mock_server/README.md)，通过 `http://ticket-mock:9001` 访问。部署配置和启动命令见该文档。

## 目录

```text
api/maxkb.py              MaxKB 管理端与应用端接口适配
core/engine.py            YAML 加载、参数化数据处理、请求、断言、清理
core/sse.py               SSE 事件解析与完整性检查
core/database.py          PostgreSQL 只读查询
cases/                    工单用例与问答场景
mock_server/              外部工单模拟服务
testdata/                 虚构产品政策 v1、v2
tests/test_framework.py   无外部依赖的框架和 Mock 测试
tests/test_live.py        显式配置后执行的集成回归
.github/workflows/        自动冒烟、手动真实环境回归、Allure HTML
```

## YAML 场景示例

```yaml
- name: 工单查询成功
  steps:
    - path: /tickets/TK-1001
      assert:
        - {path: '$.status', value: repairing}
      extract: {ticket_id: '$.ticket_id'}
    - path: '/tickets/{{ ticket_id }}'
```

每个场景有独立变量上下文。提取规则必须命中唯一值；未定义变量立即失败。创建资源的步骤可配置 `cleanup`，框架按逆序清理，即使后续断言失败也执行。当前执行器不支持通过 YAML 执行任意 Python 代码。

## 接入真实 MaxKB

接口适配参考 **MaxKB v2.5.0** 的源代码，尚未完成真实实例联调。管理端路径 `/admin/api/workspace/...` 与应用端路径 `/chat/api/...` 应对照自己实例的 Swagger 核实；不同版本不保证兼容。

1. 部署对应版本的 MaxKB，配置自己的聊天模型和向量模型。
2. 创建专用测试知识库及绑定它的问答应用，发布应用并生成应用 API Key。提示词应要求引用资料标题、无资料时说明无法回答。
3. 从测试管理员会话获取管理端 Token。管理端 Token 与应用 API Key 分别配置。
4. 使用空的专用测试知识库执行资料更新测试。普通问答场景需要先导入 `testdata/warranty_v2.md`；更新测试需要空知识库，避免已有副本影响旧资料停用校验，因此两组分开运行。
5. 在 PowerShell 设置环境变量（`.env.example` 仅是示例，程序不会自动加载）：

```powershell
$env:MAXKB_BASE_URL="http://localhost:8080"
$env:MAXKB_CHAT_KEY="填入应用 API Key"
$env:MAXKB_ADMIN_TOKEN="填入管理端 Token"
$env:MAXKB_KNOWLEDGE_ID="专用测试知识库 ID"
$env:MAXKB_WORKSPACE="default"
$env:MAXKB_ALLOW_WRITES="1"
$env:MAXKB_DB_DSN="postgresql://测试只读用户:密码@localhost:5432/maxkb"
.\.venv\Scripts\python.exe -m pytest tests/test_live.py -k document_revision
```

普通问答和隔离测试：准备 v2 资料后，执行 `pytest tests/test_live.py -k "not document_revision"`。
当前问答断言是关键事实和资料标题的规则检查，不等同于语义质量评分，也没有宣称回答准确率。不同模型措辞可能导致规则失败，需要查看回答证据、人工复核后调整。

工单 Mock 后续接入 MaxKB 工作流时，服务地址必须从 MaxKB 容器可达；本机 `127.0.0.1` 不能直接当作另一容器的服务地址。工具参数和节点执行轨迹的端到端采集尚待实现。

## 报告与 CI

每次 push / pull request 执行框架与 Mock 冒烟。Actions 手动运行可选择 live，当前执行资料更新链路（普通问答集单独运行），需要配置 `MAXKB_BASE_URL`、`MAXKB_CHAT_KEY`、`MAXKB_ADMIN_TOKEN`、`MAXKB_KNOWLEDGE_ID`、`MAXKB_DB_DSN` 五个 repository secrets，且运行器必须能访问该测试环境。不要将本机 localhost 填到 GitHub 托管运行器。

Allure HTML 在 Actions 的 `test-reports` artifact 中，下载后使用本地 HTTP 服务打开。运行失败时也保留结果；密钥、真实企业资料和本地报告不提交到仓库。

## 设计取舍

- 参数和用例外置 YAML，复杂业务仍用 Python 表达，便于调试。
- 不对业务写请求做自动重试，避免重试造成重复创建。
- 异步状态采用有限轮询；失败或取消状态立即报错。
- 接口结果与数据库交叉验证，数据库连接启用只读模式。
- CI 默认运行可重复的框架/Mock 测试，真实模型回归显式触发，控制环境依赖和调用成本。

## 来源与贡献范围

本仓库是独立的测试框架，不包含 MaxKB 服务端源码。MaxKB 为外部开源被测系统，本项目未声称开发其知识库或 Agent 引擎。框架代码由 AI 辅助生成并通过本地测试，维护者需要继续完成真实环境联调与业务验证。

接口参考：[文档路由](https://github.com/1Panel-dev/MaxKB/blob/v2.5.0/apps/knowledge/urls.py)、[应用路由](https://github.com/1Panel-dev/MaxKB/blob/v2.5.0/apps/chat/urls.py)、[状态与数据模型](https://github.com/1Panel-dev/MaxKB/blob/v2.5.0/apps/knowledge/models/knowledge.py)。
