"""Mock Jev：用关键词规则模拟 System One 决策。

目的：买到真 key 之前，用它把整条链路跑通。
关键约束：返回的 JSON 结构必须与真实 Jev **逐字段一致**
（choice/probabilities/confidence、score/legend/probabilities/confidence、noul），
这样切换到真实 Jev 时，上层代码零改动。

它不是"假装智能"——而是一个透明、可解释的规则基线，
真实 Jev 应当在这些明显 case 上至少做到同样好。
"""
from __future__ import annotations

import math
import re

BUG_KW = ["报错", "error", "crash", "崩溃", "bug", "traceback", "exception",
          "失败", "fail", "丢失", "race condition", "注入", "injection", "漏洞",
          "vulnerab", "数据不一致", "stack trace"]
FEATURE_KW = ["希望", "支持", "feature", "能不能加", "建议", "add a", "request",
              "enhancement", "导出", "新增", "support for"]
QUESTION_KW = ["怎么", "如何", "请问", "how to", "how do", "配置", "configure",
               "是不是", "为什么", "文档", "doc"]
DUP_KW = ["重复", "duplicate", "问过", "搜了", "already", "有人问"]
NOISE_KW = ["太棒", "666", "star", "支持一下", "赞", "awesome", "great project",
            "thanks", "谢谢", "顶"]

SECURITY_KW = ["注入", "injection", "漏洞", "vulnerab", "security", "安全", "xss", "csrf"]
CRITICAL_KW = SECURITY_KW + ["数据丢失", "丢失", "data loss", "崩溃", "crash", "生产环境"]
HIGH_KW = ["并发", "qps", "紧急", "core", "无法", "不能用", "block"]


def _softmax(scores: dict[str, float]) -> dict[str, float]:
    mx = max(scores.values())
    exp = {k: math.exp(v - mx) for k, v in scores.items()}
    s = sum(exp.values())
    return {k: round(v / s, 4) for k, v in exp.items()}


def _count(text: str, kws: list[str]) -> int:
    t = text.lower()
    return sum(1 for k in kws if k.lower() in t)


def _confidence(probs: dict[str, float]) -> float:
    """置信度 = 分布集中度。最高概率与次高的差距越大越自信。"""
    vals = sorted(probs.values(), reverse=True)
    top = vals[0]
    second = vals[1] if len(vals) > 1 else 0.0
    # 映射到 [0,1]，贴近 Jev 的校准语义
    return round(min(1.0, 0.5 + (top - second)), 2)


def _is_noise(text: str) -> bool:
    """纯夸赞/灌水 -> 噪声。

    判定：噪声词命中数 >= 实质诉求信号数，且无强诉求词（报错/怎么配/希望加某功能）。
    "支持一下""希望越做越好"这类在夸赞语境里是伪 feature 信号，不算实质诉求。
    """
    noise = _count(text, NOISE_KW)
    if noise == 0:
        return False
    strong = _count(text, BUG_KW) + _count(text, QUESTION_KW) + _count(text, DUP_KW)
    # 只有强诉求（bug/问题/重复）才算实质；feature 弱词不足以推翻噪声
    return strong == 0 and noise >= 1


def _classify(text: str) -> dict:
    # 噪声优先判定 -> 均匀低置信分布（考验弃权能力，应走转人工）
    if _is_noise(text):
        probs = {"bug": 0.22, "feature": 0.28, "question": 0.28, "duplicate": 0.22}
        return {
            "type": "choice",
            "choice": max(probs, key=probs.get),
            "confidence": _confidence(probs),   # ≈0.5，低置信
            "probabilities": probs,
        }

    raw = {
        "bug": 1.0 * _count(text, BUG_KW),
        "feature": 1.0 * _count(text, FEATURE_KW),
        "question": 1.0 * _count(text, QUESTION_KW),
        "duplicate": 0.8 * _count(text, DUP_KW),
    }
    if sum(raw.values()) == 0:
        raw = {k: 0.25 for k in raw}  # 完全无信号 -> 均匀分布 -> 低置信
    probs = _softmax(raw)
    choice = max(probs, key=probs.get)
    return {
        "type": "choice",
        "choice": choice,
        "confidence": _confidence(probs),
        "probabilities": probs,
    }


def _score_severity(text: str) -> dict:
    legend = {
        "0": "Trivial: cosmetic or minor inconvenience, no real impact.",
        "1": "Normal: affects some users but a workaround exists.",
        "2": "High: breaks a core workflow for many users.",
        "3": "Critical: crash, data loss, or security vulnerability.",
    }
    if _count(text, CRITICAL_KW) > 0:
        base = {"0": 0.0, "1": 0.05, "2": 0.25, "3": 0.70}
    elif _count(text, HIGH_KW) > 0 or _count(text, BUG_KW) > 0:
        base = {"0": 0.05, "1": 0.25, "2": 0.55, "3": 0.15}
    elif _count(text, FEATURE_KW) > 0:
        base = {"0": 0.25, "1": 0.55, "2": 0.15, "3": 0.05}
    else:
        base = {"0": 0.55, "1": 0.30, "2": 0.10, "3": 0.05}
    score = round(sum(int(k) * v for k, v in base.items()), 2)
    return {
        "type": "score",
        "score": score,
        "legend": legend,
        "confidence": _confidence(base),
        "probabilities": base,
    }


def _noul_needs_human(text: str, cls: dict) -> dict:
    p = 0.2
    if _count(text, SECURITY_KW) > 0:
        p = 0.92
    elif _count(text, CRITICAL_KW) > 0:
        p = 0.85
    elif cls["choice"] == "bug":
        p = 0.65
    elif cls["choice"] == "feature":
        p = 0.5
    elif cls["choice"] in ("question", "duplicate"):
        p = 0.2
    # 噪声：没把握，给个中间偏低
    if _count(text, NOISE_KW) > 0 and cls["confidence"] < 0.6:
        p = 0.3
    return {"type": "noul", "noul": round(p, 2)}


def evaluate(state: dict, questions: dict) -> dict:
    """模拟 POST /v1/systemone 的返回。只认我们定义的三问。"""
    text = f"{state.get('title', '')} {state.get('body', '')}"
    cls = _classify(text)
    answers = {}
    for qid, q in questions.items():
        qt = q.get("type")
        if qt == "choice":
            answers[qid] = cls
        elif qt == "score":
            answers[qid] = _score_severity(text)
        elif qt == "noul":
            answers[qid] = _noul_needs_human(text, cls)
    return {
        "model": "mock-jev-1.0",
        "answers": answers,
        "usage": {"input_tokens": len(text), "output_tokens": 0},
    }
