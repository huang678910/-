"""Actions 专用 GitHub REST 客户端；只支持读仓库/Issue、追加标签和评论。"""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.request


LABELS = {
    "bug", "feature", "question", "duplicate", "high-priority",
    "needs-review", "needs-maintainer", "triage-failed", "suspicious",
}


class GitHubError(RuntimeError):
    """可安全显示的 GitHub 操作错误，不包含响应正文、凭证或请求头。"""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def reply_marker(number: int) -> str:
    return f"<!-- triageflow:issue:{number} -->"


class GitHubClient:
    def __init__(self, repository: str, token: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            raise ValueError("仓库格式必须为 owner/repo")
        if any(part in (".", "..") for part in repository.split("/")):
            raise ValueError("仓库路径无效")
        if not token:
            raise ValueError("缺少 GITHUB_TOKEN")
        self.repository = repository
        self._token = token
        self._opener = urllib.request.build_opener(_NoRedirect())

    def _request(self, method: str, path: str, payload: dict | None = None):
        request = urllib.request.Request(
            f"https://api.github.com/repos/{self.repository}{path}",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None,
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self._token}",
                "X-GitHub-Api-Version": "2026-03-10",
                "Content-Type": "application/json",
                "User-Agent": "TriageFlow-Actions-Demo",
            },
            method=method,
        )
        try:
            with self._opener.open(request, timeout=20) as response:
                raw = response.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise GitHubError("GitHub 响应过大，停止处理")
            return json.loads(raw)
        except urllib.error.HTTPError as exc:
            code = exc.code
            exc.close()
            raise GitHubError(f"GitHub API 请求失败（HTTP {code}）") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise GitHubError("GitHub API 连接失败，未自动重试写操作") from None
        except (ValueError, UnicodeDecodeError):
            raise GitHubError("GitHub API 返回无效 JSON") from None

    @staticmethod
    def _issue_path(number: int) -> str:
        if type(number) is not int or number <= 0:
            raise ValueError("Issue 编号必须是正整数")
        return f"/issues/{number}"

    def get_repository(self) -> dict:
        return self._request("GET", "")

    def get_issue(self, number: int) -> dict:
        return self._request("GET", self._issue_path(number))

    def has_reply(self, number: int) -> bool:
        path = self._issue_path(number)
        for page in range(1, 11):
            comments = self._request("GET", f"{path}/comments?per_page=100&page={page}")
            if not isinstance(comments, list) or not all(isinstance(c, dict) for c in comments):
                raise GitHubError("GitHub 评论列表格式无效")
            for comment in comments:
                user = comment.get("user") or {}
                body = comment.get("body") or ""
                if (user.get("login") == "github-actions[bot]" and user.get("type") == "Bot"
                        and reply_marker(number) in body):
                    return True
            if len(comments) < 100:
                return False
        raise GitHubError("评论超过本次扫描上限，无法确认是否已回复，停止写入")

    def add_labels(self, number: int, labels: list[str]) -> None:
        path = self._issue_path(number)
        if not labels or len(labels) > 10 or any(label not in LABELS for label in labels):
            raise ValueError("标签必须来自白名单且不超过 10 个")
        self._request("POST", f"{path}/labels", {"labels": labels})

    def comment(self, number: int, body: str) -> None:
        path = self._issue_path(number)
        if not isinstance(body, str) or not body or len(body) > 60000:
            raise ValueError("评论内容为空或超长")
        if reply_marker(number) not in body:
            raise ValueError("评论缺少去重标记")
        self._request("POST", f"{path}/comments", {"body": body})
