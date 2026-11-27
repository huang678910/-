"""TriageFlow CLI 入口：端到端跑通分诊 demo。

用法：
    python -m triageflow.main          # 跑全部 sample issues
    python -m triageflow.main --json   # 输出 JSON
"""
from __future__ import annotations

import argparse
import json

from . import config
from .agent.graph import build_graph
from .github import adapter
from .triage.schema import Action

_ICON = {Action.AUTO_REPLY: "🟢 自动回复", Action.DRAFT: "🟡 存草稿", Action.ESCALATE: "🔴 转人工"}


def run(as_json: bool = False) -> list[dict]:
    graph = build_graph()
    issues = adapter.fetch_issues()
    out = []
    for iss in issues:
        state = graph.invoke({"issue": iss})
        r = state["result"]
        plan = adapter.apply(r)
        out.append({"result": r.to_dict(), "github_plan": plan})

    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return out

    print(f"\n{'='*70}\nTriageFlow 分诊结果  (JEV_MODE={config.JEV_MODE}, GITHUB_MODE={config.GITHUB_MODE})\n{'='*70}")
    for item in out:
        r = item["result"]
        act = Action(r["action"])
        hit = f" | 命中Wiki[{r['wiki_hit']}]" if r["wiki_hit"] else ""
        print(f"\n#{r['number']}  {_ICON[act]}  "
              f"type={r['issue_type']}(conf={r['type_confidence']}) "
              f"sev={r['severity']} needs_human={r['needs_human']}{hit}")
        print(f"   理由: {r['reason']}")
        print(f"   标签: {', '.join(r['suggested_labels'])}")
        plan = item["github_plan"]
        if plan["comment"]:
            print(f"   💬 将回复: {plan['comment'].splitlines()[0]} ...")
        elif plan["escalate"]:
            print("   ⤴ 转人工队列，@维护者")
        else:
            print("   📝 已存草稿，待维护者确认")
    print(f"\n{'='*70}\n共 {len(out)} 条。自动回复 "
          f"{sum(1 for i in out if i['result']['action']=='auto_reply')} / "
          f"草稿 {sum(1 for i in out if i['result']['action']=='draft')} / "
          f"转人工 {sum(1 for i in out if i['result']['action']=='escalate')}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    run(as_json=args.json)
