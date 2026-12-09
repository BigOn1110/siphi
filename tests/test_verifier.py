"""Tests for siphi-core/verifier.py.

What each test must prove:
    - The verifier catches an unsourced claim (a claim with no source).
    - A draft whose claims all have sources passes.
    - A draft with no claims and no links passes (nothing to check).

Run: python3 -m unittest discover -s tests -v
"""

import os
import sys
import unittest

CORE_DIR = os.path.join(os.path.dirname(__file__), "..", "siphi-core")
sys.path.insert(0, os.path.abspath(CORE_DIR))

from verifier import verify_draft  # noqa: E402


class TestVerifier(unittest.TestCase):
    def test_flags_exactly_the_unsourced_claim(self):
        """A draft with one invented claim must flag exactly that claim."""
        draft = {
            "claims": [
                {"text": "The market grew 12% in 2025.", "sources": ["https://example.com/report"]},
                {"text": "The mayor announced a new park.", "sources": []},  # invented
                {"text": "Three suppliers operate in the area.", "sources": ["https://example.com/list"]},
            ],
            "links": [],
        }
        result = verify_draft(draft)
        self.assertFalse(result["passed"])
        self.assertEqual(len(result["flagged"]), 1)
        self.assertEqual(result["flagged"][0]["text"], "The mayor announced a new park.")

    def test_passes_when_every_claim_has_a_source(self):
        draft = {
            "claims": [
                {"text": "The market grew 12% in 2025.", "sources": ["https://example.com/report"]},
            ],
            "links": [],
        }
        result = verify_draft(draft)
        self.assertTrue(result["passed"])
        self.assertEqual(result["flagged"], [])

    def test_empty_draft_passes(self):
        result = verify_draft({"claims": [], "links": []})
        self.assertTrue(result["passed"])

    def test_empty_claim_text_with_no_source_is_still_flagged(self):
        draft = {"claims": [{"text": "", "sources": []}], "links": []}
        result = verify_draft(draft)
        self.assertFalse(result["passed"])


if __name__ == "__main__":
    unittest.main()
