"""Tests for the held-out citation evaluation, split isolation and leakage checks."""
import json

import pytest

from evaluation import holdout
from evidence.citation import CONTRADICTED, NO_CITATION, NOT_APPLICABLE, SUPPORTED, UNSUPPORTED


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

    def test_support_without_evidence_is_not_a_perfect_score(self):
        cases = [
            _case(
                "empty-evidence",
                "苹果支付5亿美元和解金",
                [],
                "support",
                [_source("s1", "苹果支付5亿美元和解金。")],
            )
        ]
        report = holdout.evaluate_citations(cases)

        assert report["tp"] == 0
        assert report["fp"] == 0
        assert report["fn"] == 1
        assert report["precision"] is None
        assert report["precision"] != 1.0
        assert report["recall"] == 0.0
        assert report["accuracy"] == 0.0
        assert report["f1"] is None
        assert report["confusion"]["support"][NO_CITATION] == 1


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

    def test_url_aliases_are_normalized(self):
        dev = [{"caseId": "W31-e00", "sources": [{"url": "https://example.com/dev?b=2&a=1"}]}]
        cases = [
            _case(
                "h1",
                "微软发布新款操作系统",
                ["s1"],
                "insufficient",
                [_source("s1", "微软发布新款操作系统。", "http://www.example.com/dev/?a=1&b=2#top")],
                week="2026-W21",
            )
        ]
        problems = holdout.check_leakage(cases, dev)
        assert any("来源 URL 与回放集重复" in problem for problem in problems)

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

    def test_analysis_only_dev_still_detects_text_leakage(self):
        dev = [
            {
                "caseId": "W31-e00",
                "analysis": {"materialContent": "苹果支付5亿美元和解金并承认降速"},
            }
        ]
        cases = [
            _case(
                "h1",
                "苹果支付5亿美元和解金并承认降速",
                ["s1"],
                "support",
                [_source("s1", "苹果支付5亿美元和解金并承认降速。")],
            )
        ]
        problems = holdout.check_leakage(cases, dev)
        assert any("断言与回放集近似重复" in problem for problem in problems)

    def test_near_duplicate_source_body_is_reported(self):
        body = "甲公司发布年度报告，全年营业收入同比增长百分之十，净利润保持稳定。"
        dev = [
            {
                "caseId": "W31-e00",
                "sources": [{"sourceId": "d1", "url": "https://example.com/dev", "content": body}],
            }
        ]
        cases = [
            _case(
                "h1",
                "乙公司更换办公地址",
                ["s1"],
                "insufficient",
                [_source("s1", body, "https://example.com/holdout")],
                week="2026-W21",
            )
        ]
        problems = holdout.check_leakage(cases, dev)
        assert any("来源正文与回放集近似重复" in problem for problem in problems)

    def test_calibration_split_must_be_disjoint(self):
        calibration = [
            _case("cal-1", "微软发布新款操作系统", ["s1"], "insufficient", [_source("s1", "微软发布新款操作系统。")], week="2026-W24")
        ]
        cases = [
            _case("h1", "苹果发布新款手机", ["s1"], "insufficient", [_source("s1", "苹果发布新款手机。")], week="2026-W24")
        ]
        problems = holdout.check_leakage(cases, [], calibration)
        assert any("周份与校准集重叠" in problem for problem in problems)


class TestRealFixture:
    def test_fixture_has_expected_test_and_calibration_distribution(self):
        cases = holdout.load_cases()
        calibration = holdout.load_calibration_cases()
        assert len(cases) == 31
        assert len(calibration) == 6
        counts = {gold: sum(1 for case in cases if case["gold"] == gold) for gold in holdout.GOLD_LABELS}
        calibration_counts = {gold: sum(1 for case in calibration if case["gold"] == gold) for gold in holdout.GOLD_LABELS}
        assert counts == {"support": 19, "insufficient": 9, "refute": 3}
        assert calibration_counts == {"support": 4, "insufficient": 1, "refute": 1}
        assert all(case["week"] != "2026-W24" for case in cases)

    def test_fixture_does_not_leak_into_replay_set(self):
        cases = holdout.load_cases()
        calibration = holdout.load_calibration_cases()
        assert holdout.check_leakage(cases, holdout.load_dev_cases(), calibration) == []

    def test_real_test_split_metrics_are_pinned(self):
        report = holdout.evaluate_citations(holdout.load_cases())
        assert report["cases"] == 31
        assert report["tp"] == 17
        assert report["fp"] == 5
        assert report["tn"] == 7
        assert report["fn"] == 2
        assert report["precision"] == 0.7727
        assert report["recall"] == 0.8947
        assert report["f1"] == 0.8293
        assert report["accuracy"] == 0.7742
        assert report["predicted_counts"][SUPPORTED] == 22
        assert report["predicted_counts"][UNSUPPORTED] == 7
        assert report["predicted_counts"][CONTRADICTED] == 2
        assert report["predicted_counts"][NO_CITATION] == 0
        assert report["predicted_counts"][NOT_APPLICABLE] == 0
        assert report["refute_total"] == 3
        assert report["refute_contradicted"] == 1
        assert {error["caseId"] for error in report["errors"]} == {
            "holdout-w21-04",
            "holdout-w21-07",
            "holdout-w21-09",
            "holdout-w22-15",
            "holdout-w26-29",
            "holdout-w26-33",
            "holdout-w29-40",
        }

    def test_report_renders_rates_split_and_limits(self):
        report = holdout.evaluate_citations(holdout.load_cases())
        text = holdout.format_report(report, [], len(holdout.load_calibration_cases()))
        assert "支持判定精确率 0.773" in text
        assert "测试切分：W21/W22/W26/W27/W29" in text
        assert "校准切分另有 6 例" in text
        assert "单人标注" in text
        assert "不衡量检索覆盖" in text


class TestContractFixture:
    def test_contract_fixture_is_scored_as_declared(self):
        cases = holdout.load_cases(holdout.CONTRACT_PATH)
        report = holdout.evaluate_citations(cases)
        assert len(cases) == 9
        assert report["cases"] == 9
        assert report["gold_counts"] == {"support": 3, "insufficient": 4, "refute": 2}
        assert report["tp"] == 3
        assert report["fp"] == 0
        assert report["tn"] == 6
        assert report["fn"] == 0
        assert report["precision"] == 1.0
        assert report["recall"] == 1.0
        assert report["f1"] == 1.0
        assert report["accuracy"] == 1.0
        assert report["refute_total"] == 2
        assert report["refute_contradicted"] == 1
        assert report["confusion"]["refute"][CONTRADICTED] == 1
        assert report["predicted_counts"][NO_CITATION] == 1
        assert report["predicted_counts"][NOT_APPLICABLE] == 1
        assert report["errors"] == []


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

    def test_rejects_calibration_week_in_test_split(self, tmp_path):
        case = _case("h1", "苹果支付5亿美元和解金", ["s1"], "support", [_source("s1", "苹果支付5亿美元和解金。")], week="2026-W24")
        path = tmp_path / "cases.json"
        path.write_text(json.dumps({"cases": [case]}), encoding="utf-8")
        with pytest.raises(ValueError, match="校准周"):
            holdout.load_cases(path)
