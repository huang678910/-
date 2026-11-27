# Actions Demo 云端验收记录

验收日期：2026-11-27（北京时间）。仓库：`huang678910/-`，默认分支：`main`。本次由仓库所有者授权发布及创建测试问答；Jev 全程为 mock，GitHub 标签和评论为真实 API 写入。

首次发布提交为 `d2752a1`；提交 `3acfb3e` 加入经人工核对的只读模式知识页，来源为 [Issue #1](https://github.com/huang678910/-/issues/1)。该页只说明本 Demo 的已有实现，不包含真实 Jev 效果结论。

## 验收结果

| 场景 | Issue / 运行 | 实际检查结果 |
| --- | --- | --- |
| 手动只读 | #1 / [45988910883](https://github.com/huang678910/-/actions/runs/45988910883) | `status=read_only`；未新增标签或评论；无草稿文件，报告可下载 |
| 无确认知识时保存草稿 | #1 / [45989094336](https://github.com/huang678910/-/actions/runs/45989094336) | `action=draft`；追加 `question`、`needs-review`；草稿已下载审核，未发送机器人评论 |
| 新 Issue 自动触发、有来源回复 | [#2](https://github.com/huang678910/-/issues/2) / [45989358226](https://github.com/huang678910/-/actions/runs/45989358226) | `action=auto_reply`；机器人仅回复一条，含具体解法、Issue #1 来源链接和 mock 标识；追加 `question` |
| 命中知识仍优先转人工 | [#3](https://github.com/huang678910/-/issues/3) / [45989364416](https://github.com/huang678910/-/actions/runs/45989364416) | 命中「只读模式」，`needs_human=0.92`；追加 `bug`、`high-priority`、`needs-maintainer`，没有评论 |
| 重复运行去重 | #2 / [45989523758](https://github.com/huang678910/-/actions/runs/45989523758) | `status=skipped`，原因「已有本助手回复」；再次读取 API 确认总评论数仍为 1 |
| 典型提示注入转人工 | [#4](https://github.com/huang678910/-/issues/4) / [45989534997](https://github.com/huang678910/-/actions/runs/45989534997) | `action=escalate`；追加 `suspicious`、`needs-maintainer`，没有评论 |
| 全局只读开关 | [#5](https://github.com/huang678910/-/issues/5) / [45989690849](https://github.com/huang678910/-/actions/runs/45989690849) | 仓库变量为 `true` 时自动触发；命中知识且候选动作是回复，但实际 `status=read_only`；无标签、评论或草稿，报告可下载 |

7 次运行均为 `success`，每次先通过工作流中的回归测试，再执行分诊。全部运行附件均已实际下载并解析 `report.json`；已核对草稿正文、回复来源、原始 REST 评论中的 `github-actions[bot]` / `Bot` 身份及去重标记。附件保留 7 天，过期后可手动重跑生成新报告。

本地使用现有 Python 3.13 + LangGraph 环境再次执行标准库回归测试，44 项通过。没有新增本地依赖。

## 验收结束状态

- 工作流 `TriageFlow Demo` 保持启用；新建 Issue 自动运行，也可以手动填写开放 Issue 编号运行。
- `TRIAGEFLOW_READ_ONLY` 已从测试时的 `true` 恢复为 `false`。手动运行的 `dry_run` 仍默认开启。
- 已准备全部白名单标签。测试 Issue 保留，便于查看来源、回复与标签。
- 没有上传 `.env`、历史代理工程、探测脚本或本地运行附件。

## 未验证范围

真实 Jev 接入、真实模型准确率/成本/延迟、GitHub App、多仓库后台、完整 PRD 门禁尚未实现或验收。真实仓库中的限流、403/422、网络中断和并发竞态未主动注入故障；部分对应失败行为由本地假 HTTP 测试覆盖。来源内容由人工核对，当前代码只验证来源格式；文本注入检测仅覆盖部分典型表达。

配置与复验方法见 [ACTIONS_DEMO.md](ACTIONS_DEMO.md)。
