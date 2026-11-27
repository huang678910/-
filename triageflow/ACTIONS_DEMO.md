# GitHub Actions Demo 使用与验收

本阶段用 mock Jev 验证 Issue → 分诊 → 门禁 → 标签 / 回复 / 草稿的链路。无需真实 Jev key，不部署后端或数据库。真实模型准确率、成本与延迟仍未验证。

## 1. 发布前准备

将项目根目录下的 `.github/`、`.gitignore` 和 `triageflow/` 放入你拥有写权限的 **GitHub.com 公开测试仓库默认分支**。`.github/` 必须位于仓库根目录。

只发布 Demo 需要的文件；不要上传 `.env`、Netlify 代理目录、历史探测脚本或本地运行附件。当前 Demo 已经用户确认发布到 `huang678910/-` 的 `main` 分支，并完成云端验收，证据见 [CLOUD_ACCEPTANCE.md](CLOUD_ACCEPTANCE.md)。

在仓库的 Issues → Labels 中预先创建下列标签。程序只会向触发的 Issue 追加标签，不会创建或修改仓库级标签。

```text
bug
feature
question
duplicate
high-priority
needs-review
needs-maintainer
triage-failed
suspicious
```

仓库需启用 Issues 和 Actions，并允许本工作流声明的 `contents: read` 与 `issues: write` 权限。如果组织策略不允许写权限，请先用手动只读运行检查报告。无须创建个人 PAT；工作流使用运行时提供的 `GITHUB_TOKEN`。

## 2. 自动与手动运行

新建 Issue 会触发 `.github/workflows/triageflow.yml`。Issue 编辑、评论、关闭和 PR 不会触发此工作流。

手动入口：Actions → TriageFlow Demo → Run workflow。选择默认分支，填本仓库中一个开放 Issue 的编号。`dry_run` 默认勾选，此时只生成报告；取消勾选才会真实追加标签或发送评论。非默认分支的手动运行会被跳过。

工作流先安装现有 `requirements.txt` 中的依赖并运行回归测试，通过后才处理目标 Issue。使用 Python 3.13 和 LangGraph；外部 Actions 固定为完整提交 SHA。Issue 标题、正文从 GitHub API 读取，未经 shell 拼接或执行。

## 3. 第一版的实际行为

| 条件 | GitHub 上的行为 | 运行附件 |
| --- | --- | --- |
| 需人工、安全风险、低置信 | 追加 `needs-maintainer` 等标签，不发评论 | 分诊报告 |
| 中置信，或高置信但无确认解法 | 追加 `needs-review` 等标签，不发评论 | 草稿 + 分诊报告 |
| 命中维护者确认的知识页、来源有效且无需人工 | 追加类型标签，最多发一条含解法、来源与 mock 标识的评论 | 分诊报告 |
| 分诊失败或响应非法 | 追加 `triage-failed`、`needs-maintainer`，输出 warning | 分诊报告 |
| 检测到部分典型提示注入文本 | 追加 `suspicious`、`needs-maintainer`，不发评论 | 分诊报告 |
| PR、已关闭 Issue、私有仓库、已有本助手回复 | 跳过，不执行写操作 | 跳过原因 |
| GitHub 403 / 422 / 限流 / 网络错误 | 停止后续操作，运行失败，不自动重试写请求 | 脱敏失败报告 |

报告中 `completed` 表示本次计划已执行，不表示 Issue 已解决。`read_only` 表示仅生成了计划；`skipped` 表示准入或去重跳过；`failed` 表示处理失败。

已发送评论通过隐藏标记与 `github-actions[bot]` 身份去重。手动与自动运行共享单 Issue 并发组。重复运行可能再次追加相同标签或重新生成草稿，但不会因这些操作产生重复标签；不会仅为了记录处理状态发送空评论。删除助手评论后重新运行可以再次回复，因此这不是永久幂等账本。

只操作触发的单个 Issue，每次最多一条评论、最多十个白名单标签；没有关闭、删除、合并、自动改代码或自动提交知识库的操作。评论最多扫描十页，每页一百条；超过上限且无法确认是否已回复时停止写入。

## 4. 下载、审核与发送草稿

打开一次运行的详情页，在 Summary 查看摘要，在 Artifacts 下载 `triageflow-<编号>-<run_id>-<attempt>` 压缩包。附件保留七天，包含：

- `reports/report.json`：分诊结果或跳过 / 失败原因，不复制 Issue 正文或 token。
- `reports/report.md`：可读报告。
- `drafts/issue-<编号>.md`：仅草稿分支生成，需维护者审核、编辑后手动粘贴到 Issue 发送。

草稿不会由后续运行自动发布。只读运行不生成草稿文件，候选回复可在 JSON 报告中检查。GitHub 依赖安装或测试阶段失败时尚无报告，需查看该步骤日志。

## 5. 手动确认知识页

线上只检索 `triageflow/data/confirmed_wiki/*.md`。当前附带一页人工核对的只读模式 Demo 知识，来源为本仓库 Issue #1；旧 `data/wiki/` 中的两页模板仅用于本地 mock 示例，不参与 Actions 自动回复。将 Demo 复制到其他仓库时，需先人工核实并替换为该仓库自己的历史问答来源，否则会因跨仓库来源校验转为草稿。

在历史 Issue 已解决后，由维护者核对真实解法与适用范围，使用现有 WikiPage 格式写一页 Markdown，人工提交到默认分支。以下是格式模板，提交前必须替换占位内容，不能把模板当成真实知识：

```markdown
---
title: 实际问题名称
keywords: [实际英文关键词, 实际中文关键词]
sources: [https://github.com/OWNER/REPO/issues/历史编号]
---

维护者核实的具体解法、适用版本和必要限制。
```

保持 frontmatter 一行一个字段、列表为逗号分隔的简单值。当前是原有的轻量解析器，不支持完整 YAML 语法。`sources` 支持本仓库历史 Issue 的完整 URL 或 `#编号`，所有来源都必须符合格式且不能指向当前触发 Issue；暂不接受外部网页和跨仓库来源。来源没有内容、不是允许的格式或正文超长时转草稿。

来源格式校验不会联网证明历史 Issue 确实解决，也不会判断答案是否过时；知识真实性由提交者确认。本阶段不接收 Issue 正文作为知识入库指令，也不把分诊回复自动写入知识库。线上检索仍为 mock 关键词重叠检索，阈值和命中质量尚未经过真实数据标定。

## 6. 关闭写操作

在 Settings → Secrets and variables → Actions → Variables 新建仓库变量：

```text
TRIAGEFLOW_READ_ONLY=true
```

后续启动的运行将仅分诊和生成报告，不发送评论、不追加标签、不保存草稿。恢复时将变量改为 `false`。这不是对已启动运行的即时撤销；需要立即停止时，在 Actions 中取消正在运行的任务，或禁用工作流。已发送的评论和标签不会自动回滚。

## 7. 本地验证

从包含 `triageflow/` 的项目根目录运行：

```bash
python -m unittest discover -s triageflow/tests -v
python -m triageflow.main --json
python -m triageflow.eval.run_eval
```

回归测试使用临时目录和假的 GitHub 响应，不调用真实写 API。现有环境已安装 LangGraph 时检查实际使用图编排，否则覆盖顺序降级执行；无须为运行测试新增依赖。

本地 CLI 仍使用 `GITHUB_MODE=mock`，其结果是动作计划，不代表已向 GitHub 发出评论。Actions 的真实 API 接入入口是 `python -m triageflow.actions`，它由工作流提供事件文件、仓库、Issue 编号与 token；不能用本地 CLI 的 `GITHUB_MODE=real` 替代。

## 8. 云端复验步骤

1. 先创建一个普通使用问题，手动勾选 `dry_run`：应有只读报告，Issue 无新增标签或评论。
2. 对同一问题取消 `dry_run`：未添加确认知识页时应打 `needs-review` 并提供可下载草稿，不发评论。
3. 手动审核草稿，在该历史 Issue 中填写并验证解法；把确认后的知识页提交到 `confirmed_wiki/`。
4. 新建包含同类关键词的问题：应收到一条包含真实解法和历史 Issue 链接的评论。
5. 手动重跑第 4 步的 Issue：应被去重跳过，评论数不增加。
6. 新建安全风险或数据丢失问题：应转人工，即使命中相似知识也不回复。
7. 开启只读变量，再创建普通问题：应仅有报告，没有新增评论和标签。

2026-11-27 已在 `huang678910/-` 完成以上验收，并额外验证典型提示注入转人工；真实 token 权限、标签/评论写入及全部 7 次运行附件下载均已核对。首次冷启动草稿测试在提交确认知识页之前完成。运行链接、Issue 和检查结果见 [CLOUD_ACCEPTANCE.md](CLOUD_ACCEPTANCE.md)。有限的文本注入检测不等于通用安全防护；mock 评测也不代表真实模型准确率。
