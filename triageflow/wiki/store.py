"""LLM Wiki 存储层：带 frontmatter 的本地 markdown 页面。

与 RAG 的本质区别：知识在"入库时"就被编译成结构化页面（含 sources 溯源、
解法正文、关键词），查询时直接命中，而不是检索时现算。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .. import config


@dataclass
class WikiPage:
    slug: str                       # 文件名（不含扩展名）
    title: str
    keywords: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)   # 溯源：来自哪些 Issue
    solution: str = ""              # 解法正文（命中后直接回复）

    def to_markdown(self) -> str:
        kw = ", ".join(self.keywords)
        src = ", ".join(self.sources)
        return (
            "---\n"
            f"title: {self.title}\n"
            f"keywords: [{kw}]\n"
            f"sources: [{src}]\n"
            "---\n\n"
            f"{self.solution}\n"
        )


_FM = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.S)


def _parse(path: Path) -> WikiPage:
    text = path.read_text(encoding="utf-8")
    m = _FM.match(text)
    meta, body = ({}, text)
    if m:
        body = m.group(2).strip()
        for line in m.group(1).splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()

    def _list(val: str) -> list[str]:
        val = val.strip().lstrip("[").rstrip("]").strip()
        return [x.strip() for x in val.split(",") if x.strip()]

    return WikiPage(
        slug=path.stem,
        title=meta.get("title", path.stem),
        keywords=_list(meta.get("keywords", "")),
        sources=_list(meta.get("sources", "")),
        solution=body,
    )


def load_all() -> list[WikiPage]:
    config.WIKI_DIR.mkdir(parents=True, exist_ok=True)
    return [_parse(p) for p in sorted(config.WIKI_DIR.glob("*.md"))]


def save(page: WikiPage) -> Path:
    config.WIKI_DIR.mkdir(parents=True, exist_ok=True)
    path = config.WIKI_DIR / f"{page.slug}.md"
    path.write_text(page.to_markdown(), encoding="utf-8")
    return path
