"""Jev 客户端：mock / 真实 HTTP 统一入口。

买 key 前 JEV_MODE=mock；买 key 后改环境变量即可切真实模型，上层零改动。
真实 HTTP 兼容三种后端（Netlify 代理 / OpenRouter / 官方），差异仅在 URL 和鉴权头。
"""
from __future__ import annotations

import json
import urllib.request

from .. import config
from . import mock


def _http_evaluate(state: dict, questions: dict) -> dict:
    mode = config.JEV_MODE
    base = config.JEV_BASE_URL

    if mode == "netlify":
        url = base + "/v1/systemone"
        headers = {"Content-Type": "application/json", "x-jev-key": config.JEV_PROXY_KEY}
        body = {"state": state, "questions": questions}
    elif mode in ("openrouter", "typesafe"):
        url = base + "/v1/systemone"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.JEV_API_KEY}",
        }
        body = {"model": config.JEV_MODEL, "state": state, "questions": questions}
    else:
        raise ValueError(f"未知 JEV_MODE: {mode}")

    req = urllib.request.Request(
        url, data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers=headers, method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    # Netlify/官方直接返回 {answers}；个别网关包一层 result
    return data.get("result", data)


def evaluate(state: dict, questions: dict) -> dict:
    """统一入口。返回 {"answers": {...}} 结构。"""
    if config.JEV_MODE == "mock":
        return mock.evaluate(state, questions)
    return _http_evaluate(state, questions)
