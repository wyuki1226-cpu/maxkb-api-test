# 2026-12-12 本地业务验收记录

本记录引用维护者在本机完成的一轮运行及已经生成的 Allure JSON 文件。本轮整理仅复用这些结果，没有重新执行用例或调用模型。

## 运行结果

- 命令：`.\.venv\Scripts\python.exe -m pytest practice -v -s --tb=short --alluredir=reports/practice-allure-results --clean-alluredir`
- pytest 终端汇总：`20 passed in 613.69s`（来源：本轮终端截图）。
- Allure 结果文件：20 条；通过 20，失败 0，异常 0，跳过 0。
- Allure 用例时间范围：2026-12-12T19:15:58+08:00 至 2026-12-12T19:26:02+08:00。
- 结果目录：`reports/practice-allure-results`，属于本地 Git 忽略目录。

## 覆盖分组

| 分组 | 数量 |
|---|---:|
| 知识库、文档、检索、政策更新与数据库 | 11 |
| 智能体问答与会话历史隔离 | 4 |
| 工单成功、404、500、缺号追问、读取超时 | 5 |

## 本轮用例清单

| 用例 | 状态 |
|---|---|
| `test_chat_isolation` | passed |
| `test_chat_scenarios[follow_up]` | passed |
| `test_chat_scenarios[no_answer]` | passed |
| `test_chat_scenarios[warranty]` | passed |
| `test_create_knowledge` | passed |
| `test_document_database` | passed |
| `test_knowledge_documents` | passed |
| `test_knowledge_list` | passed |
| `test_knowledge_pagination[10]` | passed |
| `test_knowledge_pagination[1]` | passed |
| `test_knowledge_pagination[30]` | passed |
| `test_knowledge_pagination[5]` | passed |
| `test_knowledge_retrieval` | passed |
| `test_policy_revision` | passed |
| `test_ticket_tool_cases[missing_ticket_id]` | passed |
| `test_ticket_tool_cases[not_found]` | passed |
| `test_ticket_tool_cases[service_error]` | passed |
| `test_ticket_tool_cases[success]` | passed |
| `test_ticket_tool_cases[timeout]` | passed |
| `test_upload_document` | passed |

## 证据与范围

对话与工单用例保留问题、SSE 原始响应和拼接正文；工单用例还保留解析后的工具调用记录和最终回答。工具执行过程与最终回答分别断言。

本记录中的 20 条是 `practice/` 的真实 MaxKB 联调用例。`tests/test_framework.py` 的框架与 Mock 检查单独运行，GitHub Actions 默认选择后者；本机这套业务回归尚未自动接入托管 CI。

实际工具代码和智能体提示词快照已保存到 `tool_scripts/`、`docs/`，配置方法见 [MaxKB 联调配置](maxkb-setup.md)。
