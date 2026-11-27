"""置信度三档门禁。

这是整个项目的技术灵魂：用"架构"补"模型精度"。
Jev 精度不是最高（官方 benchmark 67.8%），但靠显式门禁兜底——
宁可不答，也不乱答。门禁 = 一等公民，不是事后规则。
"""
from __future__ import annotations

from .schema import Action
from .. import config


def decide(
    issue_type: str,
    type_confidence: float,
    needs_human: float,
    wiki_hit: str | None,
) -> tuple[Action, str]:
    """返回 (动作, 可审计理由)。

    判定顺序（短路优先级从高到低）：
      Jev 判需人工    -> 转人工（安全/数据丢失/情绪等）
      知识库命中      -> 自动回复
      置信度 >= AUTO  -> 自动回复
      置信度 >= DRAFT -> 存草稿待确认
      其余            -> 转人工

    此处仅实现动作路由；响应校验由编排执行，Actions 入口负责准入与写操作约束。
    """
    # 需要人工时，即使知识库命中也不能自动回复。
    if needs_human >= 0.7:
        return Action.ESCALATE, f"needs_human={needs_human:.2f}≥0.70，判定需维护者亲自处理"

    if wiki_hit:
        return Action.AUTO_REPLY, f"命中知识库[{wiki_hit}]，复用历史解法自动回复"

    # 高置信自动回复
    if type_confidence >= config.GATE_AUTO:
        return Action.AUTO_REPLY, f"type={issue_type} conf={type_confidence:.2f}≥{config.GATE_AUTO}，自动回复"

    # 中置信存草稿
    if type_confidence >= config.GATE_DRAFT:
        return Action.DRAFT, f"conf={type_confidence:.2f}∈[{config.GATE_DRAFT},{config.GATE_AUTO})，存草稿待确认"

    # 低置信转人工
    return Action.ESCALATE, f"conf={type_confidence:.2f}<{config.GATE_DRAFT}，置信不足转人工"
