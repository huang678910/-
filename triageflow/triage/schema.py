"""领域数据模型。用 dataclass，不引第三方以降低依赖。"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional


class Action(str, Enum):
    """门禁判定后的三种系统动作。"""
    AUTO_REPLY = "auto_reply"      # 高置信：自动回复
    DRAFT = "draft"               # 中置信：存草稿待维护者确认
    ESCALATE = "escalate"         # 低置信 / 需人工：转人工队列


@dataclass
class Issue:
    """一条待分诊的 GitHub Issue。"""
    number: int
    title: str
    body: str
    author: str = "unknown"
    labels: list[str] = field(default_factory=list)

    def to_state(self) -> dict:
        """转成 Jev 的 state 入参（结构化对象）。"""
        return {"title": self.title, "body": self.body}


@dataclass
class TriageResult:
    """Jev 分诊 + 门禁判定后的完整结果。"""
    number: int
    issue_type: str                     # bug / feature / question / duplicate
    type_confidence: float
    severity: float                     # 0-3 的概率加权分
    needs_human: float                  # 0-1
    action: Action
    reason: str                         # 为什么走这个动作（可审计）
    wiki_hit: Optional[str] = None      # 命中的知识页名（秒回来源）
    draft_reply: Optional[str] = None   # 起草的回复正文
    suggested_labels: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["action"] = self.action.value
        return d
