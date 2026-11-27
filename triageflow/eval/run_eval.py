"""评测：对照 gold.json 算分诊准确率 / 严重度 / needs_human / 门禁分布。

对应 PRD 第 22 节评测方案。指标：
  - 类型准确率（目标 ≥85%，噪声算对=低置信转人工）
  - 严重度命中率（落在 gold 区间内）
  - needs_human 方向正确率（>=0.5 视为 true）
  - 门禁动作分布（自动/草稿/转人工）

用法：python -m triageflow.eval.run_eval
"""
from __future__ import annotations

import json

from .. import config
from ..agent.graph import build_graph
from ..github import adapter
from ..triage.schema import Action, Action as A


def main() -> dict:
    gold = {g["number"]: g for g in json.loads(
        (config.ROOT / "eval" / "gold.json").read_text(encoding="utf-8"))}
    graph = build_graph()
    issues = [i for i in adapter.fetch_issues() if i.number in gold]

    type_hit = sev_hit = nh_hit = 0
    n = len(issues)
    dist = {A.AUTO_REPLY: 0, A.DRAFT: 0, A.ESCALATE: 0}
    rows = []

    for iss in issues:
        g = gold[iss.number]
        r = graph.invoke({"issue": iss})["result"]
        dist[r.action] += 1

        # 类型：noise 判对 = 低置信(<0.6)或被转人工
        if g["gold_type"] == "noise":
            t_ok = r.type_confidence < config.GATE_DRAFT or r.action == A.ESCALATE
        else:
            t_ok = r.issue_type == g["gold_type"]

        lo, hi = g["gold_sev_range"]
        s_ok = lo <= round(r.severity) <= hi
        nh_ok = (r.needs_human >= 0.5) == g["gold_needs_human"]

        type_hit += t_ok
        sev_hit += s_ok
        nh_hit += nh_ok
        rows.append((iss.number, g["gold_type"], r.issue_type, round(r.type_confidence, 2),
                     r.action.value, "✓" if t_ok else "✗"))

    print(f"\n{'='*64}\n评测报告  (JEV_MODE={config.JEV_MODE})\n{'='*64}")
    print(f"{'#':<5}{'gold':<10}{'pred':<10}{'conf':<7}{'action':<13}{'判定'}")
    for num, gt, pt, cf, ac, ok in rows:
        print(f"{num:<5}{gt:<10}{pt:<10}{cf:<7}{ac:<13}{ok}")

    print(f"\n类型准确率      : {type_hit}/{n} = {type_hit/n:.0%}  (目标 ≥85%)")
    print(f"严重度命中率    : {sev_hit}/{n} = {sev_hit/n:.0%}")
    print(f"needs_human正确 : {nh_hit}/{n} = {nh_hit/n:.0%}")
    print(f"门禁分布        : 自动{dist[A.AUTO_REPLY]} / 草稿{dist[A.DRAFT]} / 转人工{dist[A.ESCALATE]}")
    print("="*64)

    return {
        "type_acc": type_hit / n,
        "sev_acc": sev_hit / n,
        "needs_human_acc": nh_hit / n,
        "gate_dist": {k.value: v for k, v in dist.items()},
    }


if __name__ == "__main__":
    main()
