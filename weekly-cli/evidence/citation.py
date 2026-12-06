"""Deterministic checks that a cited source actually supports a claim.

`quality.validate_claim_references` answers a narrower question: does the
cited id resolve to a source at all?  A citation can resolve and still say
nothing like the sentence it is attached to.  The checks here look at the cited
text itself: shared character bigrams, numbers, and negation polarity.

The rules are lexical and conservative.  A mismatch is usually provable (the
number is absent, the source is about a different city); a lexical match is
only evidence of support, not proof.  Results are therefore reported with the
reason and overlap so a reviewer can see what the check actually established.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

from evidence.claims import _MIN_BIGRAMS, _bigrams, split_sentences

# Verification needs a higher bar than `supporting_source_ids`'s 0.10
# discovery threshold.  At 0.10 a source that merely repeats the entity name
# ("极兔速递发布运营数据" for a claim about an investigation) counts as
# support.  Requiring roughly a third of the claim's bigrams still tolerates
# paraphrase, but not a shared subject alone.
CITATION_OVERLAP_THRESHOLD = 0.30

SUPPORTED = "supported"
UNSUPPORTED = "unsupported"
CONTRADICTED = "contradicted"
NO_CITATION = "no_citation"
NOT_APPLICABLE = "not_applicable"

_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")

# Multi-character markers only.  A bare "未" also occurs in 未来, and a bare
# "无" in 无论, so single-character forms would flag ordinary prose.
_NEGATION_MARKERS: tuple[str, ...] = (
    "没有", "并没有", "并非", "否认", "缺乏", "不存在", "无关",
    "尚未", "并未", "未曾", "未能", "未获", "未予", "未发现",
    "未出现", "无法", "不得", "不会", "不再", "不是", "绝非",
)


@dataclass(frozen=True)
class CitationCheck:
    """Outcome of checking one claim against the sources it cites."""

    claim_id: str
    status: str
    reason: str
    source_ids: tuple[str, ...] = ()
    missing_source_ids: tuple[str, ...] = ()
    overlap: float = 0.0


def _field(obj, name: str, default=None):
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _negated(text: str) -> bool:
    return any(marker in text for marker in _NEGATION_MARKERS)


def _source_body(source) -> str:
    return " ".join(
        str(part or "")
        for part in (
            _field(source, "title", ""),
            _field(source, "snippet", ""),
            _field(source, "content", ""),
        )
    )


def _best_matching_sentence(body: str, grams: set[str]) -> str:
    sentences = split_sentences(body) or [body]
    scored = []
    for sentence in sentences:
        sentence_grams = _bigrams(sentence)
        if not sentence_grams:
            continue
        scored.append((len(grams & sentence_grams) / len(grams), sentence))
    if not scored:
        return body
    return max(scored, key=lambda item: item[0])[1]


def check_claim_citation(claim, sources: Iterable) -> CitationCheck:
    """Check whether the sources cited by *claim* support its statement.

    No source is not automatically a failure: UNKNOWN and VALUE_JUDGMENT
    statements are not assertions about the world.  Every other claim without a
    citation is reported as NO_CITATION.
    """
    statement = str(_field(claim, "statement", "") or "").strip()
    claim_id = str(_field(claim, "claimId", "?") or "?")
    claim_type = str(_field(claim, "type", "") or "")
    cited = [str(i) for i in (_field(claim, "evidenceIds", None) or []) if i]

    if not cited:
        if claim_type in ("UNKNOWN", "VALUE_JUDGMENT"):
            return CitationCheck(
                claim_id, NOT_APPLICABLE, "该类断言不要求来源引用"
            )
        return CitationCheck(claim_id, NO_CITATION, "断言没有引用任何来源")

    by_id = {
        str(_field(source, "sourceId", "") or ""): source
        for source in sources or []
    }
    resolved = [by_id[source_id] for source_id in cited if source_id in by_id]
    missing = tuple(source_id for source_id in cited if source_id not in by_id)
    source_ids = tuple(sorted({str(_field(s, "sourceId", "") or "") for s in resolved}))

    if not resolved:
        return CitationCheck(
            claim_id,
            UNSUPPORTED,
            f"引用来源不存在：{'、'.join(missing)}",
            source_ids=source_ids,
            missing_source_ids=missing,
        )

    body = "\n".join(_source_body(source) for source in resolved)
    grams = _bigrams(statement)
    if len(grams) < _MIN_BIGRAMS:
        return CitationCheck(
            claim_id,
            NOT_APPLICABLE,
            "断言过短，无法核验引用内容",
            source_ids=source_ids,
            missing_source_ids=missing,
        )

    body_grams = _bigrams(body)
    overlap = len(grams & body_grams) / len(grams) if body_grams else 0.0
    if overlap < CITATION_OVERLAP_THRESHOLD:
        return CitationCheck(
            claim_id,
            UNSUPPORTED,
            f"引用来源仅覆盖断言片段的 {overlap:.0%}，低于 "
            f"{CITATION_OVERLAP_THRESHOLD:.0%} 阈值",
            source_ids=source_ids,
            missing_source_ids=missing,
            overlap=round(overlap, 4),
        )

    claim_numbers = set(_NUMBER_RE.findall(statement))
    missing_numbers = sorted(
        number for number in claim_numbers if number not in body
    )
    if missing_numbers:
        return CitationCheck(
            claim_id,
            UNSUPPORTED,
            f"断言中的数字未出现在引用来源：{'、'.join(missing_numbers)}",
            source_ids=source_ids,
            missing_source_ids=missing,
            overlap=round(overlap, 4),
        )

    matching_sentence = _best_matching_sentence(body, grams)
    if _negated(statement) != _negated(matching_sentence):
        return CitationCheck(
            claim_id,
            CONTRADICTED,
            "引用来源的否定/肯定极性与断言相反",
            source_ids=source_ids,
            missing_source_ids=missing,
            overlap=round(overlap, 4),
        )

    reason = f"引用来源覆盖断言片段的 {overlap:.0%}，数字与否定极性一致"
    if missing:
        reason += f"；另有引用不存在：{'、'.join(missing)}"
    return CitationCheck(
        claim_id,
        SUPPORTED,
        reason,
        source_ids=source_ids,
        missing_source_ids=missing,
        overlap=round(overlap, 4),
    )


def check_claims_citations(claims: Iterable, sources: Iterable) -> list[CitationCheck]:
    """Run `check_claim_citation` over a claim sequence."""
    source_list = list(sources or [])
    return [check_claim_citation(claim, source_list) for claim in claims or []]
