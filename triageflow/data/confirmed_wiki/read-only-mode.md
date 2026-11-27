---
title: 只读模式
keywords: [triageflow_read_only, dry_run]
sources: [https://github.com/huang678910/-/issues/1]
---

在仓库 Settings → Secrets and variables → Actions → Variables 中设置 `TRIAGEFLOW_READ_ONLY=true`，后续启动的 TriageFlow Actions Demo 运行会继续分诊并生成报告，但不会追加标签、发送评论或保存草稿；候选回复可在 JSON 报告中查看。恢复写入时将该变量改为 `false`。

只想让一次手动运行保持只读时，在 Actions → TriageFlow Demo → Run workflow 中勾选默认开启的 `dry_run`，并填写开放 Issue 编号。`dry_run` 只影响本次手动运行；全局变量为 `true` 时，即使取消勾选也不会写入。

这些开关不撤销已经启动的运行。需要立即停止时，在 Actions 中取消正在运行的任务，或禁用工作流；已产生的评论和标签不会自动回滚。

适用范围：本仓库 TriageFlow Actions Demo 的 mock 阶段。此页由项目助手按仓库所有者授权手工整理，已核对代码、历史问答及云端只读运行报告；不代表真实 Jev 模型效果。
