"""门禁的人工优先级与三档边界。"""
import unittest
from unittest.mock import patch

from triageflow import config
from triageflow.triage.gate import decide
from triageflow.triage.schema import Action


class GateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.config = patch.multiple(config, GATE_AUTO=0.8, GATE_DRAFT=0.6)
        self.config.start()
        self.addCleanup(self.config.stop)

    def test_human_required_overrides_wiki_hit(self) -> None:
        for needs_human in (0.7, 0.99):
            with self.subTest(needs_human=needs_human):
                action, _ = decide("bug", 1.0, needs_human, "known-answer")
                self.assertEqual(action, Action.ESCALATE)

    def test_human_required_overrides_high_confidence(self) -> None:
        action, _ = decide("bug", 1.0, 0.7, None)
        self.assertEqual(action, Action.ESCALATE)

    def test_wiki_hit_can_be_used_without_human_requirement(self) -> None:
        action, _ = decide("question", 0.5, 0.69, "known-answer")
        self.assertEqual(action, Action.AUTO_REPLY)

    def test_confidence_boundaries(self) -> None:
        cases = (
            (0.0, Action.ESCALATE),
            (0.5999, Action.ESCALATE),
            (0.6, Action.DRAFT),
            (0.7999, Action.DRAFT),
            (0.8, Action.AUTO_REPLY),
            (1.0, Action.AUTO_REPLY),
        )
        for confidence, expected in cases:
            with self.subTest(confidence=confidence):
                action, _ = decide("question", confidence, 0.2, None)
                self.assertEqual(action, expected)


if __name__ == "__main__":
    unittest.main()
