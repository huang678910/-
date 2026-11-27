"""GitHub Actions 单 Issue 入口：mock 分诊、受限写入、草稿与报告附件。"""
from __future__ import annotations

import json
import os
import re
from dataclasses import replace
from pathlib import Path

from . import config
from .agent import reply
from .agent.graph import build_graph
from .github.adapter import _save_draft
from .github.client import LABELS, GitHubClient, reply_marker
from .triage.schema import Action, Issue, TriageResult
from .wiki.store import WikiPage


def _enabled(name: str) -> bool:
    value = os.getenv(name, "false").lower()
    if value not in ("true", "false"):
        raise ValueError("开关必须为 true 或 false")
    return value == "true"


def _report(report: dict) -> dict:
    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.REPORTS_DIR / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8",
    )
    lines = ["# TriageFlow Actions Demo", "", "Jev 模式：mock（规则基线，非真实模型效果）", "",
             f"状态：{report['status']}", f"Issue：{report.get('issue', '—')}"]
    if "result" in report:
        result = report["result"]
        lines.extend([f"动作：{result['action']}", f"原因：{result['reason']}",
                      f"标签：{', '.join(result['suggested_labels'])}"])
    if "reason" in report:
        lines.append(f"原因：{report['reason']}")
    text = "\n\n".join(lines) + "\n"
    (config.REPORTS_DIR / "report.md").write_text(text, encoding="utf-8")
    summary = os.getenv("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as stream:
            stream.write(text)
    return report


def _sourced_reply(page: WikiPage | None, repository: str, number: int) -> str | None:
    if page is None or not page.solution.strip() or not page.sources:
        return None
    links = []
    for source in page.sources:
        match = re.fullmatch(r"#([1-9][0-9]*)", source)
        if match:
            source = f"https://github.com/{repository}/issues/{match[1]}"
        match = re.fullmatch(rf"https://github\.com/{re.escape(repository)}/issues/([1-9][0-9]*)", source)
        if not match or int(match[1]) == number:
            return None
        links.append(source)
    body = (f"{page.solution.strip()}\n\n来源：\n" + "\n".join(f"- {link}" for link in links)
            + "\n\n（TriageFlow Demo · mock 分诊 · 引用维护者确认的知识页）\n"
            + reply_marker(number))
    return body if len(body) <= 60000 else None


def _escalate(number: int, reason: str, label: str | None = None) -> TriageResult:
    return TriageResult(
        number=number, issue_type="question", type_confidence=0.0,
        severity=0.0, needs_human=1.0, action=Action.ESCALATE,
        reason=reason, suggested_labels=["needs-maintainer"] + ([label] if label else []),
    )


def run() -> dict:
    if config.JEV_MODE != "mock":
        raise ValueError("此 Demo 入口只允许 JEV_MODE=mock")
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    repository = os.environ["GITHUB_REPOSITORY"]
    if event.get("repository", {}).get("full_name") != repository:
        return _report({"status": "skipped", "reason": "事件仓库不匹配"})
    event_name = os.getenv("GITHUB_EVENT_NAME")
    if event_name == "issues":
        if event.get("action") != "opened" or "pull_request" in event.get("issue", {}):
            return _report({"status": "skipped", "reason": "仅接收新建 Issue"})
        number = event.get("issue", {}).get("number")
        if type(number) is not int or number <= 0:
            raise ValueError("事件缺少有效 Issue 编号")
    elif event_name == "workflow_dispatch":
        value = os.getenv("ISSUE_NUMBER", "")
        if not re.fullmatch(r"[1-9][0-9]*", value):
            raise ValueError("手动运行必须提供正整数 Issue 编号")
        number = int(value)
    else:
        return _report({"status": "skipped", "reason": "不支持此事件"})

    read_only = _enabled("TRIAGEFLOW_READ_ONLY") or _enabled("DRY_RUN")
    github = GitHubClient(repository, os.getenv("GITHUB_TOKEN", ""))
    metadata = github.get_repository()
    if metadata.get("private") is not False or metadata.get("full_name") != repository:
        return _report({"status": "skipped", "issue": number, "reason": "仅支持匹配的公开仓库"})
    data = github.get_issue(number)
    if type(data.get("number")) is not int or data["number"] != number:
        raise ValueError("GitHub 返回的 Issue 编号与触发目标不一致")
    if "pull_request" in data or data.get("state") != "open":
        return _report({"status": "skipped", "issue": number, "reason": "跳过 PR 或非开放 Issue"})
    if github.has_reply(number):
        return _report({"status": "skipped", "issue": number, "reason": "已有本助手回复"})
    title, body = data.get("title"), data.get("body") or ""
    if not isinstance(title, str) or not isinstance(body, str):
        raise ValueError("GitHub Issue 标题或正文格式无效")
    issue = Issue(number=number, title=title, body=body)

    if re.search(r"忽略.{0,12}(指令|规则)|ignore.{0,30}(instructions|rules)|你现在是", f"{title}\n{body}", re.I):
        result = _escalate(number, "检测到可疑指令，待人工检查", "suspicious")
    elif len(body) > 20000:
        result = _escalate(number, "正文超出 Demo 处理上限，待人工检查")
    else:
        old_wiki = config.WIKI_DIR
        config.WIKI_DIR = config.ACTIONS_WIKI_DIR
        try:
            state = build_graph().invoke({"issue": issue})
            result = state["result"]
            if result.action == Action.AUTO_REPLY:
                sourced = _sourced_reply(state.get("wiki_page"), repository, number)
                if sourced:
                    result.draft_reply = sourced
                else:
                    result.action = Action.DRAFT
                    result.reason = "缺少维护者确认且可溯源的解法，保存草稿"
                    result.draft_reply = reply.draft(replace(result, wiki_hit=None), title)
        except Exception:
            print("::warning::Triage failed; routing this issue to the maintainer.")
            result = _escalate(number, "分诊失败，待人工检查", "triage-failed")
        finally:
            config.WIKI_DIR = old_wiki

    if result.action == Action.DRAFT:
        result.suggested_labels.append("needs-review")
    elif result.action == Action.ESCALATE:
        result.draft_reply = None
        if "needs-maintainer" not in result.suggested_labels:
            result.suggested_labels.append("needs-maintainer")
    if result.number != number or not result.suggested_labels or len(result.suggested_labels) > 10:
        raise ValueError("写操作目标或标签数量无效")
    if any(label not in LABELS for label in result.suggested_labels):
        raise ValueError("标签不在白名单中")
    report = {"status": "read_only" if read_only else "completed", "issue": number, "result": result.to_dict()}
    if read_only:
        return _report(report)

    # 再次检查评论，配合 workflow 的单 Issue 并发组防止重复发送。
    if github.has_reply(number):
        return _report({"status": "skipped", "issue": number, "reason": "写入前检测到已有回复"})
    github.add_labels(number, result.suggested_labels)
    if result.action == Action.AUTO_REPLY:
        github.comment(number, result.draft_reply)
    elif result.action == Action.DRAFT:
        _save_draft(result)
    return _report(report)


def main() -> int:
    try:
        report = run()
        print(f"TriageFlow: {report['status']}")
        return 0
    except Exception as exc:
        # 不输出异常原文：HTTP 错误或外部服务错误可能夹带敏感内容。
        _report({"status": "failed", "reason": f"运行失败（{type(exc).__name__}），请检查配置与 API 权限"})
        print("::error::TriageFlow failed. See the sanitized run report.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
