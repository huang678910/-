"""TriageFlow 的三问定义（Jev 的核心用法：一次调用并行三问）。

三问对应 PRD 第 13 节的分诊三要素：
  issue_type  (choice) -> 是什么类型
  severity    (score)  -> 有多严重
  needs_human (noul)   -> 是否需要维护者亲自处理
"""

QUESTIONS = {
    "issue_type": {
        "type": "choice",
        "instructions": "Classify this GitHub issue into exactly one category based on its content.",
        "criteria": {
            "bug": "A defect report: something is broken, crashes, errors, or behaves wrong.",
            "feature": "A request for new functionality or enhancement.",
            "question": "A usage question or how-to; the answer likely exists in docs.",
            "duplicate": "Clearly a repeat of a common or known issue.",
        },
    },
    "severity": {
        "type": "score",
        "instructions": "Rate the severity and urgency of this GitHub issue.",
        "criteria": [
            "Trivial: cosmetic or minor inconvenience, no real impact.",
            "Normal: affects some users but a workaround exists.",
            "High: breaks a core workflow for many users.",
            "Critical: crash, data loss, or security vulnerability.",
        ],
    },
    "needs_human": {
        "type": "noul",
        "instructions": (
            "Does this issue require the maintainer to personally handle it, "
            "rather than being answerable by an automated bot from docs?"
        ),
        "criteria": {
            "true": "Requires human judgment: unclear reproduction steps, conflicting reports, security or data-loss claims, or an upset user.",
            "false": "Answerable automatically: docs, README, or a standard reply already cover it, or it is clearly a duplicate.",
        },
    },
}
