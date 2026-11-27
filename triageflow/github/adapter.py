"""本地 CLI 数据源与动作计划；Actions 的真实请求由 github/client.py 执行。

mock : 读本地 sample_issues.json；回写动作打印到控制台（不真调 API）
real : 此批量 CLI 尚未接入；单 Issue 真实处理请使用 triageflow.actions。

mock 模式：AUTO_REPLY 返回评论计划；DRAFT 存本地草稿；ESCALATE 返回转人工计划。
"""
from __future__ import annotations

import json

from .. import config
from ..triage.schema import Action, Issue, TriageResult


def fetch_issues() -> list[Issue]:
    if config.GITHUB_MODE == "mock":
        data = json.loads(config.SAMPLE_ISSUES.read_text(encoding="utf-8"))
        return [Issue(**d) for d in data]
    raise NotImplementedError(
        "此 CLI 仅支持 mock；Actions 单 Issue 真实接入请运行 python -m triageflow.actions。"
    )


def apply(result: TriageResult) -> dict:
    """根据门禁动作执行 GitHub 侧操作。mock 下仅返回"将要做什么"。"""
    plan = {
        "issue": result.number,
        "labels": result.suggested_labels,
        "comment": None,
        "escalate": False,
    }
    if result.action == Action.AUTO_REPLY:
        plan["comment"] = result.draft_reply
    elif result.action == Action.DRAFT:
        plan["comment"] = None  # 存草稿，不发
        _save_draft(result)
    elif result.action == Action.ESCALATE:
        plan["escalate"] = True

    if config.GITHUB_MODE == "real":
        raise NotImplementedError("此 CLI 不执行真实回写；请使用 triageflow.actions。")
    return plan


def _save_draft(result: TriageResult) -> None:
    config.DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
    path = config.DRAFTS_DIR / f"issue-{result.number}.md"
    path.write_text(
        f"# 草稿 · Issue #{result.number}\n\n"
        f"类型: {result.issue_type} (conf={result.type_confidence})\n"
        f"动作: {result.action.value}\n理由: {result.reason}\n\n"
        f"---\n{result.draft_reply}\n",
        encoding="utf-8",
    )
