"""检查真实 REST 请求边界、评论分页与凭证脱敏。"""
import io
import json
import unittest
import urllib.error
import urllib.request
from unittest.mock import Mock

from triageflow.github.client import GitHubClient, GitHubError, reply_marker


def response(data):
    return io.BytesIO(json.dumps(data).encode("utf-8"))


class GitHubClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = GitHubClient("owner/repo", "fake-test-token")
        self.transport = Mock()
        self.client._opener = self.transport

    def test_comment_uses_scoped_endpoint_and_authorization(self) -> None:
        self.transport.open.return_value = response({"id": 1})
        body = "Confirmed solution.\n" + reply_marker(12)
        self.client.comment(12, body)
        request = self.transport.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.github.com/repos/owner/repo/issues/12/comments")
        self.assertEqual(request.method, "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer fake-test-token")
        self.assertEqual(json.loads(request.data), {"body": body})
        self.transport.open.assert_called_once()

    def test_labels_append_without_replacing_existing_labels(self) -> None:
        self.transport.open.return_value = response([])
        self.client.add_labels(12, ["bug", "needs-maintainer"])
        request = self.transport.open.call_args.args[0]
        self.assertEqual(request.method, "POST")
        self.assertTrue(request.full_url.endswith("/issues/12/labels"))
        self.assertEqual(json.loads(request.data), {"labels": ["bug", "needs-maintainer"]})

    def test_bot_marker_on_second_page_is_detected(self) -> None:
        marker = reply_marker(12)
        first = [{"body": marker, "user": {"login": "reporter", "type": "User"}}] * 100
        second = [{"body": marker, "user": {"login": "github-actions[bot]", "type": "Bot"}}]
        self.transport.open.side_effect = [response(first), response(second)]
        self.assertTrue(self.client.has_reply(12))
        self.assertIn("page=2", self.transport.open.call_args.args[0].full_url)

    def test_human_or_other_bot_marker_does_not_suppress_reply(self) -> None:
        comments = [
            {"body": reply_marker(12), "user": {"login": "reporter", "type": "User"}},
            {"body": reply_marker(12), "user": {"login": "other[bot]", "type": "Bot"}},
        ]
        self.transport.open.return_value = response(comments)
        self.assertFalse(self.client.has_reply(12))

    def test_comment_scan_limit_fails_closed(self) -> None:
        self.transport.open.side_effect = [response([{"body": "x"}] * 100) for _ in range(10)]
        with self.assertRaises(GitHubError):
            self.client.has_reply(12)
        self.assertEqual(self.transport.open.call_count, 10)

    def test_unknown_labels_too_many_labels_and_invalid_target_never_reach_network(self) -> None:
        for labels in (["arbitrary"], ["bug"] * 11, []):
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                self.client.add_labels(12, labels)
        for number in (0, -1, True, "12/../13"):
            with self.subTest(number=number), self.assertRaises(ValueError):
                self.client.get_issue(number)
        with self.assertRaises(ValueError):
            self.client.comment(12, "Missing marker")
        self.transport.open.assert_not_called()

    def test_http_errors_are_sanitized_and_not_retried(self) -> None:
        for status in (403, 422, 429):
            with self.subTest(status=status):
                self.transport.reset_mock()
                self.transport.open.side_effect = urllib.error.HTTPError(
                    "https://api.github.com", status, "fake-test-token", {},
                    io.BytesIO(b'fake-test-token in response body'),
                )
                with self.assertRaises(GitHubError) as caught:
                    self.client.add_labels(12, ["bug"])
                self.assertIn(str(status), str(caught.exception))
                self.assertNotIn("fake-test-token", str(caught.exception))
                self.transport.open.assert_called_once()

    def test_connection_error_is_sanitized(self) -> None:
        self.transport.open.side_effect = urllib.error.URLError("fake-test-token")
        with self.assertRaises(GitHubError) as caught:
            self.client.get_issue(12)
        self.assertNotIn("fake-test-token", str(caught.exception))

    def test_invalid_json_is_rejected(self) -> None:
        self.transport.open.return_value = io.BytesIO(b"not-json")
        with self.assertRaises(GitHubError):
            self.client.get_issue(12)

    def test_credentials_are_not_forwarded_to_redirect_targets(self) -> None:
        from triageflow.github.client import _NoRedirect
        handler = _NoRedirect()
        request = urllib.request.Request("https://api.github.com")
        self.assertIsNone(handler.redirect_request(request, None, 302, "", {}, "https://example.com"))

    def test_invalid_repository_cannot_escape_api_scope(self) -> None:
        for repository in ("owner/repo/../other", "owner/..", "https://example.com", "owner/repo?x=y"):
            with self.subTest(repository=repository), self.assertRaises(ValueError):
                GitHubClient(repository, "fake-test-token")


if __name__ == "__main__":
    unittest.main()
