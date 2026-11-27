"""回复起草。

真实版这里会调生成式 LLM 写回复；mock 阶段用模板，
因为本项目的技术重点是"分诊+门禁+沉淀"，回复生成不是核心。
模板按 issue_type 分流，命中知识库时直接引用历史解法。
"""
from __future__ import annotations

from ..triage.schema import TriageResult


def draft(result: TriageResult, title: str) -> str:
    if result.wiki_hit:
        return (
            f"你好，这个问题和已知条目 [[{result.wiki_hit}]] 相似，可参考其中的解法。\n"
            f"（由分诊助手自动回复 · 来源可追溯）"
        )
    if result.issue_type == "question":
        return (
            "你好，这看起来是一个使用问题。请先确认是否已查阅 README / 文档的对应章节；"
            "若仍未解决，请补充：操作系统、版本号、完整报错日志，便于定位。\n"
            "（分诊助手起草 · 待维护者确认）"
        )
    if result.issue_type == "feature":
        return (
            "感谢建议！已记录为功能请求。维护者会评估优先级，"
            "如方便请补充具体使用场景与期望行为。\n（分诊助手起草 · 待维护者确认）"
        )
    if result.issue_type == "duplicate":
        return (
            "这个问题可能与已有 Issue 重复，建议检索历史记录；"
            "若确认重复将合并处理。\n（分诊助手起草 · 待维护者确认）"
        )
    # bug
    return (
        "已收到 bug 报告并标记。为加快定位，请提供最小复现步骤、"
        "期望行为与实际行为、以及环境信息。\n（分诊助手起草 · 待维护者确认）"
    )
