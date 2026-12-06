"""Tests for the deterministic citation support checker."""

from evidence.citation import (
    CONTRADICTED,
    NO_CITATION,
    NOT_APPLICABLE,
    SUPPORTED,
    UNSUPPORTED,
    check_claim_citation,
)
from schema import ClaimRecord, SourceRecord


def _source(source_id: str, content: str, title: str = "") -> SourceRecord:
    return SourceRecord(sourceId=source_id, title=title, content=content)


def _claim(statement: str, evidence_ids: list[str], claim_type: str = "FACT"):
    return ClaimRecord(
        claimId="c1",
        statement=statement,
        type=claim_type,
        evidenceIds=evidence_ids,
    )


class TestSupported:
    def test_source_repeats_the_assertion(self):
        check = check_claim_citation(
            _claim("2026年5月22日留神峪煤矿瓦斯爆炸造成82人死亡", ["s1"]),
            [_source("s1", "2026年5月22日，留神峪煤矿发生瓦斯爆炸，造成82人死亡。")],
        )
        assert check.status == SUPPORTED, check.reason
        assert check.source_ids == ("s1",)

    def test_multiple_sources_support_collectively(self):
        check = check_claim_citation(
            _claim("苹果同意支付5亿美元和解金", ["s1", "s2"]),
            [
                _source("s1", "2017年苹果承认降低部分旧iPhone性能。"),
                _source("s2", "苹果同意支付5亿美元和解金以结束诉讼。"),
            ],
        )
        assert check.status == SUPPORTED, check.reason
        assert check.source_ids == ("s1", "s2")

    def test_negative_polarity_matches(self):
        check = check_claim_citation(
            _claim("本轮黄金熊市与流动性无关", ["s1"]),
            [_source("s1", "本轮黄金熊市和流动性无关。")],
        )
        assert check.status == SUPPORTED, check.reason


class TestUnsupported:
    def test_unrelated_source(self):
        check = check_claim_citation(
            _claim("极兔速递被国家邮政局立案调查", ["s1"]),
            [_source("s1", "极兔速递发布一季度运营数据，日均单量继续增长。")],
        )
        assert check.status == UNSUPPORTED
        assert "覆盖" in check.reason

    def test_number_absent_from_source(self):
        check = check_claim_citation(
            _claim("苹果同意支付5亿美元和解金", ["s1"]),
            [_source("s1", "苹果同意支付3亿美元和解金。")],
        )
        assert check.status == UNSUPPORTED
        assert "5" in check.reason

    def test_short_claim_cannot_be_checked(self):
        check = check_claim_citation(
            _claim("苹果涨价", ["s1"]),
            [_source("s1", "苹果宣布涨价。")],
        )
        assert check.status == NOT_APPLICABLE
        assert "过短" in check.reason

    def test_only_dangling_citation(self):
        check = check_claim_citation(
            _claim("苹果同意支付5亿美元和解金", ["missing"]),
            [_source("s1", "苹果同意支付5亿美元和解金。")],
        )
        assert check.status == UNSUPPORTED
        assert check.missing_source_ids == ("missing",)

    def test_partially_dangling_citation_is_flagged(self):
        check = check_claim_citation(
            _claim("苹果同意支付5亿美元和解金", ["s1", "missing"]),
            [_source("s1", "苹果同意支付5亿美元和解金以结束诉讼。")],
        )
        assert check.status == SUPPORTED, check.reason
        assert check.missing_source_ids == ("missing",)
        assert "missing" in check.reason


class TestNoCitation:
    def test_factual_claim_without_source(self):
        check = check_claim_citation(_claim("苹果涨价", []), [])
        assert check.status == NO_CITATION

    def test_unknown_does_not_require_a_source(self):
        check = check_claim_citation(_claim("事故原因尚不确定", [], "UNKNOWN"), [])
        assert check.status == NOT_APPLICABLE

    def test_value_judgment_does_not_require_a_source(self):
        check = check_claim_citation(
            _claim("平台应当公开算法规则", [], "VALUE_JUDGMENT"), []
        )
        assert check.status == NOT_APPLICABLE


class TestContradicted:
    def test_source_negates_the_assertion(self):
        check = check_claim_citation(
            _claim("该视频提供了具体技术细节", ["s1"]),
            [_source("s1", "评论指出视频缺乏技术细节，真实性存疑。")],
        )
        assert check.status == CONTRADICTED, check.reason


class TestMappingClaims:
    def test_accepts_a_mapping(self):
        check = check_claim_citation(
            {
                "claimId": "m1",
                "statement": "苹果同意支付5亿美元和解金",
                "type": "FACT",
                "evidenceIds": ["s1"],
            },
            [_source("s1", "苹果同意支付5亿美元和解金。")],
        )
        assert check.status == SUPPORTED
        assert check.claim_id == "m1"
