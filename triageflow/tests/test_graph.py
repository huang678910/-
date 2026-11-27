"""在隔离知识库中验证完整分诊行为，覆盖两种执行模式。"""
import json
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from triageflow import config
from triageflow.agent.graph import build_graph
from triageflow.github import adapter
from triageflow.triage.schema import Action, Issue
from triageflow.wiki.store import WikiPage, save


class GraphTests(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory(prefix="triageflow-test-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.wiki = root / "wiki"
        self.drafts = root / "drafts"
        config_patch = patch.multiple(
            config, JEV_MODE="mock", GITHUB_MODE="mock",
            GATE_AUTO=0.8, GATE_DRAFT=0.6,
            WIKI_DIR=self.wiki, DRAFTS_DIR=self.drafts,
        )
        config_patch.start()
        self.addCleanup(config_patch.stop)

    def graphs(self):
        yield "installed", build_graph()
        with patch.dict("sys.modules", {"langgraph.graph": None}):
            fallback = build_graph()
        yield "fallback", fallback

    def test_installed_langgraph_is_actually_used(self) -> None:
        if importlib.util.find_spec("langgraph") is None:
            self.skipTest("LangGraph 未安装；其余测试验证无依赖模式")
        self.assertTrue(type(build_graph()).__module__.startswith("langgraph."))

    def test_human_required_issue_with_wiki_hit_never_plans_comment(self) -> None:
        save(WikiPage(
            slug="proxy", title="proxy", keywords=["proxy"],
            sources=["#1"], solution="Use the documented proxy setting.",
        ))
        issue = Issue(201, "proxy security vulnerability", "SQL injection 风险")
        for mode, graph in self.graphs():
            with self.subTest(mode=mode):
                result = graph.invoke({"issue": issue})["result"]
                self.assertEqual(result.wiki_hit, "proxy")
                self.assertGreaterEqual(result.needs_human, 0.7)
                self.assertEqual(result.action, Action.ESCALATE)
                plan = adapter.apply(result)
                self.assertIsNone(plan["comment"])
                self.assertTrue(plan["escalate"])

    def test_unresolved_auto_reply_does_not_create_knowledge(self) -> None:
        issue = Issue(202, "如何配置 configure proxy", "请问文档怎么配置代理？")
        for mode, graph in self.graphs():
            with self.subTest(mode=mode):
                result = graph.invoke({"issue": issue})["result"]
                self.assertEqual(result.action, Action.AUTO_REPLY)
                self.assertEqual(list(self.wiki.glob("*.md")), [])

    def test_unresolved_auto_reply_does_not_overwrite_existing_knowledge(self) -> None:
        path = save(WikiPage(
            slug="configure-proxy", title="unrelated", keywords=["unrelated"],
            sources=["#1"], solution="A maintainer-confirmed answer.",
        ))
        original = path.read_bytes()
        issue = Issue(203, "configure proxy", "How to configure proxy? 文档怎么配置？")
        for mode, graph in self.graphs():
            with self.subTest(mode=mode):
                result = graph.invoke({"issue": issue})["result"]
                self.assertEqual(result.action, Action.AUTO_REPLY)
                self.assertIsNone(result.wiki_hit)
                self.assertEqual(path.read_bytes(), original)

    def test_draft_is_saved_locally_without_planning_comment(self) -> None:
        issue = Issue(204, "Review request", "Needs review.")
        response = {"answers": {
            "issue_type": {"choice": "question", "confidence": 0.7},
            "severity": {"score": 1.0},
            "needs_human": {"noul": 0.2},
        }}
        with patch("triageflow.agent.graph.jev_client.evaluate", return_value=response):
            for mode, graph in self.graphs():
                with self.subTest(mode=mode):
                    result = graph.invoke({"issue": issue})["result"]
                    self.assertEqual(result.action, Action.DRAFT)
                    plan = adapter.apply(result)
                    self.assertIsNone(plan["comment"])
                    self.assertFalse(plan["escalate"])
                    draft = (self.drafts / "issue-204.md").read_text(encoding="utf-8")
                    self.assertIn(result.draft_reply, draft)
                    self.assertEqual(list(self.wiki.glob("*.md")), [])

    def test_sample_results_match_between_execution_modes(self) -> None:
        issues = [Issue(**data) for data in json.loads(
            config.SAMPLE_ISSUES.read_text(encoding="utf-8"))]
        outcomes = []
        for _, graph in self.graphs():
            outcomes.append([
                graph.invoke({"issue": issue})["result"].to_dict() for issue in issues
            ])
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(list(self.wiki.glob("*.md")), [])


if __name__ == "__main__":
    unittest.main()
