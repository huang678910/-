"""LLM Wiki 的编译与命中检索。

- compile_from_issue: 把一条已解决的 Issue 编译成知识页（含溯源）
- lookup: 查找候选知识页；是否自动回复仍由分诊和门禁决定

命中检索用关键词重叠打分（mock 阶段够用）；真实版可换成向量检索，
但"入库时编译、查询时命中"的飞轮结构不变。
"""
from __future__ import annotations

import re

from .store import WikiPage, load_all, save

_STOP = {"的", "了", "是", "在", "我", "你", "请问", "怎么", "如何", "a", "an", "the",
         "to", "is", "how", "do", "i", "my", "it", "this", "that", "and", "or"}


def _tokens(text: str) -> set[str]:
    text = text.lower()
    # 中文按字 + 英文按词，粗粒度但稳
    cn = re.findall(r"[\u4e00-\u9fff]{2,}", text)
    en = re.findall(r"[a-z][a-z0-9_\-]{2,}", text)
    toks = set(cn + en)
    return {t for t in toks if t not in _STOP}


def lookup(title: str, body: str, threshold: float = 0.34) -> WikiPage | None:
    """返回命中的知识页；无命中返回 None。threshold 控制召回严格度。"""
    q = _tokens(f"{title} {body}")
    if not q:
        return None
    best, best_score = None, 0.0
    for page in load_all():
        kw = set(k.lower() for k in page.keywords) | _tokens(page.title)
        if not kw:
            continue
        overlap = len(q & kw) / len(kw)
        if overlap > best_score:
            best, best_score = page, overlap
    return best if best_score >= threshold else None


def compile_from_issue(number: int, title: str, body: str, solution: str,
                       issue_type: str) -> WikiPage:
    """把已解决 Issue 编译成知识页并落盘。sources 记录溯源。"""
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:40] or f"issue-{number}"
    kws = sorted(_tokens(f"{title} {body}"))[:12]
    page = WikiPage(
        slug=slug,
        title=title,
        keywords=kws,
        sources=[f"#{number}"],
        solution=solution or f"（{issue_type}）此问题已处理，详见原始 Issue #{number}。",
    )
    save(page)
    return page
