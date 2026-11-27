"""LangGraph 编排分诊处理流（"交警 + 专家"架构）。

  wiki_lookup → jev_triage → gate

- wiki_lookup：先查知识库，命中后仍需 Jev 判断是否应转人工
- jev_triage：Jev 一次调用并行三问（交警，高频低延迟）
- gate：判定自动回复 / 存草稿 / 转人工，并起草回复；调用方负责执行动作

普通分诊不写入知识库；已解决 Issue 的确认入库流程待接口设计后接入。

若未安装 langgraph，自动降级为等价的顺序执行（保证 mock 能裸跑）。
"""
from __future__ import annotations

import math
from typing import Any, Optional, TypedDict

from ..jev import client as jev_client
from ..jev.questions import QUESTIONS
from ..triage import gate
from ..triage.schema import Issue, TriageResult
from ..wiki import compiler
from ..wiki.store import WikiPage
from . import reply


class S(TypedDict, total=False):
    issue: Issue
    wiki_hit: Optional[str]
    wiki_page: Optional[WikiPage]
    answers: dict[str, Any]
    result: TriageResult


def n_wiki_lookup(state: S) -> S:
    iss = state["issue"]
    hit = compiler.lookup(iss.title, iss.body)
    return {"wiki_hit": hit.title if hit else None, "wiki_page": hit}


def n_jev_triage(state: S) -> S:
    iss = state["issue"]
    resp = jev_client.evaluate(iss.to_state(), QUESTIONS)
    if not isinstance(resp, dict) or not isinstance(resp.get("answers"), dict):
        raise ValueError("分诊响应缺少 answers 对象")
    return {"answers": resp["answers"]}


def n_gate(state: S) -> S:
    iss = state["issue"]
    ans = state["answers"]
    it = ans.get("issue_type")
    sev = ans.get("severity")
    nh = ans.get("needs_human")
    if not all(isinstance(answer, dict) for answer in (it, sev, nh)):
        raise ValueError("分诊响应必须包含三问结果")
    issue_type = it.get("choice")
    if issue_type not in ("bug", "feature", "question", "duplicate"):
        raise ValueError("分诊类型不在候选集中")

    def number(value: Any, maximum: float) -> float:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("分诊数值必须是数字")
        if not math.isfinite(value) or not 0 <= value <= maximum:
            raise ValueError("分诊数值超出范围")
        return float(value)

    type_conf = number(it.get("confidence"), 1.0)
    severity = number(sev.get("score"), 3.0)
    needs_human = number(nh.get("noul"), 1.0)
    wiki_hit = state.get("wiki_hit")

    action, reason = gate.decide(issue_type, type_conf, needs_human, wiki_hit)

    result = TriageResult(
        number=iss.number,
        issue_type=issue_type,
        type_confidence=type_conf,
        severity=severity,
        needs_human=needs_human,
        action=action,
        reason=reason,
        wiki_hit=wiki_hit,
        suggested_labels=[issue_type] + (["high-priority"] if severity >= 2 else []),
    )
    result.draft_reply = reply.draft(result, iss.title)
    return {"result": result}


def build_graph():
    """返回可 invoke 的编排对象；无 langgraph 时降级为顺序执行器。"""
    try:
        from langgraph.graph import END, START, StateGraph
    except Exception:
        class _Fallback:
            def invoke(self, state: S) -> S:
                for fn in (n_wiki_lookup, n_jev_triage, n_gate):
                    state.update(fn(state))
                return state
        return _Fallback()

    g = StateGraph(S)
    g.add_node("wiki_lookup", n_wiki_lookup)
    g.add_node("jev_triage", n_jev_triage)
    g.add_node("gate", n_gate)
    g.add_edge(START, "wiki_lookup")
    g.add_edge("wiki_lookup", "jev_triage")
    g.add_edge("jev_triage", "gate")
    g.add_edge("gate", END)
    return g.compile()
