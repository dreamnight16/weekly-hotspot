"""Tests for the held-out citation evaluation and its leakage checks."""
import json

import pytest

from evaluation import holdout
from evidence.citation import CONTRADICTED, SUPPORTED, UNSUPPORTED


def _source(source_id, content, url="https://example.com/a"):
    return {
        "sourceId": source_id,
        "url": url,
        "title": "来源",
        "publisher": "来源",
        "kind": "UNKNOWN",
        "content": content,
    }


def _case(case_id, claim, cited, gold, sources, week="2026-W30"):
    return {
        "caseId": case_id,
        "week": week,
        "claim": claim,
        "sources": sources,
        "citedSourceIds": cited,
        "gold": gold,
        "labelNote": "test",
    }


class TestEvaluateCitations:
    def test_scores_support_and_negatives(self):
        cases = [
            _case(
                "h1",
                "苹果支付5亿美元和解金",
                ["s1"],
                "support",
                [_source("s1", "苹果支付5亿美元和解金。")],
            ),
            _case(
                "h2",
                "苹果支付5亿美元和解金",
                ["s1"],
                "insufficient",
                [_source("s1", "微软发布新款操作系统。")],
            ),
            _case(
                "h3",
                "视频提供了具体技术细节",
                ["s1"],
                "refute",
                [_source("s1", "视频缺乏具体技术细节。")],
            ),
            _case("h4", "某公司发布新产品", [], "insufficient", [_source("s1", "其他内容。")]),
        ]
        report = holdout.evaluate_citations(cases)

        assert report["cases"] == 4
        assert report["tp"] == 1
        assert report["fp"] == 0
        assert report["tn"] == 3
        assert report["fn"] == 0
        assert report["precision"] == 1.0
        assert report["recall"] == 1.0
        assert report["accuracy"] == 1.0
        assert report["refute_total"] == 1
        assert report["refute_contradicted"] == 1
        assert report["confusion"]["refute"][CONTRADICTED] == 1
        assert report["confusion"]["support"][SUPPORTED] == 1
        assert report["confusion"]["insufficient"][UNSUPPORTED] == 1
        assert report["errors"] == []

    def test_counts_false_positive_and_false_negative(self):
        cases = [
            _case(
                "h1",
                "苹果支付5亿美元和解金",
                ["s1"],
                "support",
                [_source("s1", "苹果支付5亿美元和解金。")],
            ),
            _case(
                "h2",
                "苹果支付5亿美元和解金",
                ["s1"],
                "support",
                [_source("s1", "微软发布新款操作系统。")],
            ),
            _case(
                "h3",
                "苹果支付5亿美元和解金",
                ["s1"],
                "insufficient",
                [_source("s1", "苹果支付5亿美元和解金。")],
            ),
        ]
        report = holdout.evaluate_citations(cases)
        assert report["tp"] == 1
        assert report["fp"] == 1
        assert report["fn"] == 1
        assert report["precision"] == 0.5
        assert report["recall"] == 0.5
        assert {error["caseId"] for error in report["errors"]} == {"h2", "h3"}

    def test_empty_cases_have_no_rates(self):
        report = holdout.evaluate_citations([])
        assert report["cases"] == 0
        assert report["precision"] is None
        assert report["recall"] is None
        assert report["accuracy"] is None


class TestLeakage:
    def _dev(self):
        return [
            {
                "caseId": "W31-e00",
                "claims": [{"statement": "苹果支付5亿美元和解金并承认降速"}],
                "sources": [{"url": "https://example.com/dev"}],
            }
        ]

    def test_clean_holdout_passes(self):
        cases = [
            _case(
                "h1",
                "微软发布新款操作系统",
                ["s1"],
                "insufficient",
                [_source("s1", "微软发布新款操作系统。", "https://example.com/holdout")],
                week="2026-W21",
            )
        ]
        assert holdout.check_leakage(cases, self._dev()) == []

    def test_duplicate_case_id_is_reported(self):
        cases = [
            _case("W31-e00", "微软发布新款操作系统", ["s1"], "insufficient", [_source("s1", "微软发布新款操作系统。")])
        ]
        problems = holdout.check_leakage(cases, self._dev())
        assert any("caseId" in problem for problem in problems)

    def test_shared_week_is_reported(self):
        cases = [
            _case("h1", "微软发布新款操作系统", ["s1"], "insufficient", [_source("s1", "微软发布新款操作系统。")], week="2026-W31")
        ]
        problems = holdout.check_leakage(cases, self._dev())
        assert any("周份" in problem for problem in problems)

    def test_shared_url_is_reported(self):
        cases = [
            _case(
                "h1",
                "微软发布新款操作系统",
                ["s1"],
                "insufficient",
                [_source("s1", "微软发布新款操作系统。", "https://example.com/dev")],
            )
        ]
        problems = holdout.check_leakage(cases, self._dev())
        assert any("URL" in problem for problem in problems)

    def test_near_duplicate_claim_is_reported(self):
        cases = [
            _case(
                "h1",
                "苹果支付5亿美元和解金并承认降速",
                ["s1"],
                "support",
                [_source("s1", "苹果支付5亿美元和解金并承认降速。")],
            )
        ]
        problems = holdout.check_leakage(cases, self._dev())
        assert any("近似重复" in problem for problem in problems)


class TestRealFixture:
    def test_fixture_has_expected_distribution(self):
        cases = holdout.load_cases()
        assert len(cases) == 37
        counts = {gold: sum(1 for case in cases if case["gold"] == gold) for gold in holdout.GOLD_LABELS}
        assert counts == {"support": 23, "insufficient": 10, "refute": 4}

    def test_fixture_does_not_leak_into_replay_set(self):
        assert holdout.check_leakage(holdout.load_cases(), holdout.load_dev_cases()) == []

    def test_report_renders_rates_and_limits(self):
        report = holdout.evaluate_citations(holdout.load_cases())
        text = holdout.format_report(report)
        assert "支持判定精确率" in text
        assert "单人标注" in text
        assert "不衡量检索覆盖" in text


class TestLoadCases:
    def test_rejects_unknown_gold(self, tmp_path):
        path = tmp_path / "cases.json"
        path.write_text(
            json.dumps({"cases": [_case("h1", "苹果支付5亿美元和解金", ["s1"], "maybe", [_source("s1", "苹果支付5亿美元和解金。")])]}),
            encoding="utf-8",
        )
        with pytest.raises(ValueError, match="gold"):
            holdout.load_cases(path)

    def test_rejects_duplicate_ids(self, tmp_path):
        case = _case("h1", "苹果支付5亿美元和解金", ["s1"], "support", [_source("s1", "苹果支付5亿美元和解金。")])
        path = tmp_path / "cases.json"
        path.write_text(json.dumps({"cases": [case, case]}), encoding="utf-8")
        with pytest.raises(ValueError, match="重复"):
            holdout.load_cases(path)
