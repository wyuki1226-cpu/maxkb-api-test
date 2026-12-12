# 企业售后知识库与工单助手接口自动化测试

[![API tests](https://github.com/wyuki1226-cpu/maxkb-api-test/actions/workflows/tests.yml/badge.svg?branch=codex%2Flearning-basics)](https://github.com/wyuki1226-cpu/maxkb-api-test/actions/workflows/tests.yml)

基于 Python、pytest、Requests 的个人测试开发项目，以 [MaxKB](https://github.com/1Panel-dev/MaxKB) 为被测系统，围绕保修政策问答、知识库更新、多轮会话和售后工单查询组织测试。

## 已验证范围

**2026-12-12 本地完整业务回归：`practice/` 中 20 条用例全部通过，pytest 汇总为 `20 passed in 613.69s`。** 同一轮 Allure 报告记录 20 条通过、0 条失败。运行由维护者在本机完成，详见[本次验收记录](docs/validation-2026-12-12.md)。

| 业务范围 | 用例数 | 已验证内容 |
|---|---:|---|
| 知识库与文档 | 11 | 列表、四组分页参数、接口关联、临时知识库创建与清理、上传解析、向量化轮询、检索来源、政策版本更新、PostgreSQL 文档及分段校验 |
| 智能体问答与会话 | 4 | 单轮保修问答、多轮维修追问、知识库无答案拒答、模型历史消息的会话隔离 |
| 工单工具端到端 | 5 | 正常查询、工单不存在、服务故障、缺号追问且不调用工具、读取超时兜底 |

问答和工单用例使用真实 MaxKB 与已配置的聊天模型；Flask Mock 提供虚构的外部工单数据。工具用例分别检查函数名、输入参数、结构化返回值与最终回答，执行过程与最终回答分开断言。问答内容采用关键事实、允许表述和正则规则检查。

另有 `tests/test_framework.py` 中的 **20 条框架与 Mock 检查**，覆盖 JSONPath、Jinja2、SSE 协议、变量校验、资源清理和 HTTP 异常。它们与上述 20 条业务用例分别运行和记录；GitHub Actions 默认执行这套快速检查。

## 环境与配置

本次验证环境为 Windows、Python 3.13、MaxKB v2.5.0 和 Docker Desktop。向量模型为 maxkb-embedding，聊天模型使用已配置的 OpenAI 兼容服务。

1. 当前实操代码位于 `codex/learning-basics` 分支。
2. MaxKB、知识库、智能体、工单工具的配置见 [MaxKB 联调配置](docs/maxkb-setup.md)。
3. Docker 工单服务的部署、地址与日志命令见 [工单服务说明](mock_server/README.md)。
4. `practice/knowledge_cases.yaml` 保存业务参数与预期结果；智能体 ID、向量模型 ID 需要按实例调整。

## 安装与快速检查

Windows PowerShell：

```powershell
git clone --branch codex/learning-basics https://github.com/wyuki1226-cpu/maxkb-api-test.git
cd maxkb-api-test
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest tests/test_framework.py -q
```

快速检查会启动随机本地端口的工单 Mock，结束后关闭服务。

Linux/macOS 可使用 `python3` 创建虚拟环境，并将命令中的解释器路径改为 `.venv/bin/python`。当前业务套件的数据库适配通过 Docker 访问名为 `maxkb-study` 的容器。

## 真实业务回归

日常修改优先运行相关单条用例或模块。完整回归会调用聊天模型，按需执行：

```powershell
.\.venv\Scripts\python.exe -m pytest practice -v -s --tb=short --alluredir=reports/practice-allure-results --clean-alluredir
```

在本机终端输入 MaxKB 账号和密码，本次进程内复用鉴权凭据。`--clean-alluredir` 只清理指定结果目录，避免混入旧运行的统计。

单独运行一个工单场景：

```powershell
.\.venv\Scripts\python.exe -m pytest practice/test_tool_chat.py -k timeout -v -s --tb=short
```

临时知识库使用唯一名称，并通过 fixture 在结束时清理。上传和检索用例动态提取资源 ID；政策更新用例验证停用 v1 后，仅命中 v2 的 24 个月内容。PostgreSQL 使用只读连接检查接口结果、文档归属、分段数量和正文。

会话隔离同时检查 A 第二轮携带自己的上一轮问答、B 首轮没有历史问答。工单故障场景验证工具返回的业务错误和最终解释；缺号场景要求先追问且零次调用。

## 目录

```text
practice/knowledge_api.py       已联调的知识库管理接口
practice/chat_api.py            管理端调试会话、SSE 响应与报告附件
practice/conftest.py            本地交互登录，运行期间复用凭据
practice/waiting.py             向量化状态检查与有限轮询
practice/database_reader.py     容器内 PostgreSQL 只读查询
practice/tool_trace.py          工具输入、输出与最终回答的拆分
practice/test_*.py              当前验收的 20 条真实联调用例
practice/knowledge_cases.yaml   场景数据及预期结果
tool_scripts/query_ticket.py    MaxKB 中已验证的工单工具代码快照
core/engine.py                  YAML、JSONPath、Jinja2、通用断言及清理
core/sse.py                     SSE 事件解析与完整性检查
cases/                          初始框架的工单与问答场景
mock_server/                    Flask 工单服务与 Docker 构建文件
compose.mock.yaml               工单容器及本机浏览器端口配置
testdata/                       虚构保修政策 v1、v2
tests/test_framework.py         框架与 Mock 检查
api/maxkb.py                    初始应用端适配模板
tests/test_live.py              初始应用端集成模板，未纳入本次验收
docs/                           联调配置、提示词快照和验收记录
.github/workflows/tests.yml     GitHub Actions 与报告归档
```

`api/maxkb.py`、`core/database.py` 与 `tests/test_live.py` 保留初始的应用端/API Key 适配示例，未作为这次 20 条业务用例的验收入口。当前已验证的接口和数据库实现位于 `practice/`。

## Allure 报告

业务结果保存在 `reports/practice-allure-results`。附件包含每轮对话请求、SSE 原始响应、拼接后的响应正文，以及工具用例的结构化调用记录和最终回答。流式读取中断时保留已收到的片段。

复用已有结果生成报告，无需重新运行用例。安装 Java 17 并设置当前终端的 `JAVA_HOME` 后：

```powershell
npx.cmd --yes allure-commandline@2.34.1 serve reports/practice-allure-results --host 127.0.0.1
```

生成固定目录中的 HTML 报告：

```powershell
npx.cmd --yes allure-commandline@2.34.1 generate reports/practice-allure-results --clean -o reports/practice-allure-report
npx.cmd --yes allure-commandline@2.34.1 open reports/practice-allure-report --host 127.0.0.1
```

本地 `reports/` 目录已被 Git 忽略。验收摘要记录在 `docs/`。

## GitHub Actions 的范围

每次 push / pull request，现有 workflow 默认执行 `tests/` 中的非 `live` 框架与 Mock 用例，并生成 `test-reports` artifact。托管运行器的默认流程不执行本机 `practice/` 中需要交互登录、Docker 和模型服务的业务回归。

workflow 中保留的手动 `live` 入口对应初始 `tests/test_live.py` 应用端模板，需要另行配置可达的服务地址、应用 API Key、管理凭据和数据库连接。它未纳入本次 20 条业务验收，也不代表这些业务用例已在 CI 执行。

## 来源与贡献

本项目是独立测试项目，MaxKB 为外部开源被测系统。框架和实操代码在 AI 辅助下迭代，维护者在本机部署 MaxKB、配置知识库和工具，并完成上述真实联调。仓库保留分层封装、业务数据、已验证工具代码与提示词，以及现有运行结果的验收摘要。

接口参考：[文档路由](https://github.com/1Panel-dev/MaxKB/blob/v2.5.0/apps/knowledge/urls.py)、[调试对话路由](https://github.com/1Panel-dev/MaxKB/blob/v2.5.0/apps/application/urls.py)、[状态模型](https://github.com/1Panel-dev/MaxKB/blob/v2.5.0/apps/knowledge/models/knowledge.py)。
