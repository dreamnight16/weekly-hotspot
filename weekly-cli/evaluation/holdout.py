"""Citation evaluation on a test split separated from threshold calibration.

The replay set in evaluation/cases was used to tune the lexer thresholds, so it
cannot measure how often citations actually support their sentences.  The
citation fixture is split by week:

- test: W21/W22/W26/W27/W29, 31 cases, never used to choose a threshold;
- calibration: W24, 6 cases, including the event that set
  CITATION_OVERLAP_THRESHOLD.

Only the test split is scored.  The calibration split stays in the fixture so
its exclusion is reproducible instead of being an undocumented deletion.  The
labels are single-annotator readings of the cited source text, not a second
blind annotation; treat the numbers as a lower bound with known label noise.
"""
from __future__ import annotations

import hashlib
import json
import platform
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Support direct invocation; pytest's conftest does the same for the suite.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evidence.citation import (
    CONTRADICTED,
    NO_CITATION,
    NOT_APPLICABLE,
    SUPPORTED,
    UNSUPPORTED,
    check_claim_citation,
)
from evidence.claims import extract_claims
from schema import ClaimRecord, SourceRecord

HOLDOUT_PATH = Path(__file__).resolve().parent / "holdout" / "citation_cases.json"
CONTRACT_PATH = Path(__file__).resolve().parent / "holdout" / "citation_contract_cases.json"
DEV_CASES_DIR = Path(__file__).resolve().parent / "cases"
GOLD_LABELS = ("support", "insufficient", "refute")
SPLIT_TEST = "test"
SPLIT_CALIBRATION = "calibration"
SPLITS = (SPLIT_TEST, SPLIT_CALIBRATION)
CALIBRATION_WEEKS = ("2026-W24",)
LEAKAGE_JACCARD = 0.8
SOURCE_LEAKAGE_JACCARD = 0.8

_NON_WORD = re.compile(r"[^0-9a-zA-Z\u4e00-\u9fff]+")


def _bigrams(text: str) -> set[str]:
    compact = _NON_WORD.sub("", (text or "").lower())
    return {compact[i : i + 2] for i in range(len(compact) - 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _canonical_url(url: str) -> str:
    """Normalize the aliases that point at the same article.

    The fixture and the replay set were produced at different times, so the
    same page can appear as http/https, with or without www, with a fragment
    or a trailing slash.  Query values are kept (article ids often live there)
    but sorted so parameter order does not hide a duplicate.
    """
    raw = str(url or "").strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw if "://" in raw else "https://" + raw)
        host = (parts.hostname or "").lower()
        port = parts.port
    except ValueError:
        return raw.lower()
    if host.startswith("www."):
        host = host[4:]
    if port and not ((parts.scheme == "http" and port == 80) or (parts.scheme == "https" and port == 443)):
        host = f"{host}:{port}"
    path = re.sub(r"/+$", "", parts.path or "")
    query = urlencode(sorted(parse_qsl(parts.query, keep_blank_values=True)))
    return urlunsplit(("https", host, path, query, ""))


def _case_split(case: dict) -> str:
    split = str(case.get("split", SPLIT_TEST))
    if split not in SPLITS:
        raise ValueError(f"{case.get('caseId', '?')} 的 split 非法：{split}")
    return split


def load_cases(path: str | Path | None = None, split: str = SPLIT_TEST) -> list[dict]:
    """Load one split of the fixture.

    A split value of "all" returns both splits and is only used by tests that
    inspect the fixture itself.  The default is the scored test split.
    """
    if split not in (*SPLITS, "all"):
        raise ValueError(f"未知切分：{split}")
    target = Path(path) if path is not None else HOLDOUT_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    all_cases = payload["cases"] if isinstance(payload, dict) else payload
    seen = set()
    for case in all_cases:
        missing = [key for key in ("caseId", "claim", "sources", "citedSourceIds", "gold") if key not in case]
        if missing:
            raise ValueError(f"{case.get('caseId', '?')} 缺少字段 {missing}")
        if case["gold"] not in GOLD_LABELS:
            raise ValueError(f"{case['caseId']} 的 gold 标签非法：{case['gold']}")
        if case["caseId"] in seen:
            raise ValueError(f"重复的 caseId：{case['caseId']}")
        seen.add(case["caseId"])
        _case_split(case)
        week = str(case.get("week", ""))
        if _case_split(case) == SPLIT_TEST and week in CALIBRATION_WEEKS:
            raise ValueError(f"校准周 {week} 的案例不能进入测试切分：{case['caseId']}")
    return [case for case in all_cases if split == "all" or _case_split(case) == split]


def load_calibration_cases(path: str | Path | None = None) -> list[dict]:
    return load_cases(path, split=SPLIT_CALIBRATION)


def _check_case(case: dict):
    sources = [
        SourceRecord(
            sourceId=source["sourceId"],
            url=source.get("url", ""),
            title=source.get("title", ""),
            publisher=source.get("publisher", ""),
            kind=source.get("kind", "UNKNOWN"),
            content=source.get("content", ""),
        )
        for source in case["sources"]
    ]
    claim = ClaimRecord(
        claimId=case["caseId"],
        statement=case["claim"],
        evidenceIds=list(case["citedSourceIds"]),
        type="FACT",
    )
    return claim, check_claim_citation(claim, sources)


def _rate(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def _round(value: float | None) -> float | None:
    return round(value, 4) if value is not None else None


def evaluate_citations(cases: list[dict]) -> dict:
    """Score supported/not-supported decisions against the gold labels.

    Positive means "the cited source supports the sentence". A refuted
    citation is a negative here; contradiction detection is reported
    separately because a lexical checker can only sometimes see it.
    """
    checks = []
    confusion = {gold: {status: 0 for status in (SUPPORTED, UNSUPPORTED, CONTRADICTED, NO_CITATION, NOT_APPLICABLE)} for gold in GOLD_LABELS}
    tp = fp = tn = fn = 0
    refute_hits = 0
    refute_total = 0
    for case in cases:
        claim, check = _check_case(case)
        gold = case["gold"]
        positive = check.status == SUPPORTED
        confusion[gold][check.status] += 1
        if gold == "support" and positive:
            tp += 1
        elif gold == "support":
            fn += 1
        elif positive:
            fp += 1
        else:
            tn += 1
        if gold == "refute":
            refute_total += 1
            if check.status == CONTRADICTED:
                refute_hits += 1
        checks.append({
            "caseId": case["caseId"],
            "week": case.get("week", ""),
            "claim": claim.statement,
            "gold": gold,
            "predicted": check.status,
            "reason": check.reason,
            "overlap": round(check.overlap, 4),
            "labelNote": case.get("labelNote", ""),
        })

    precision = _rate(tp, tp + fp)
    recall = _rate(tp, tp + fn)
    f1 = _rate(2 * precision * recall, precision + recall) if precision is not None and recall is not None else None
    accuracy = _rate(tp + tn, len(checks))
    gold_counts = {gold: sum(1 for case in cases if case["gold"] == gold) for gold in GOLD_LABELS}
    predicted_counts = {status: sum(1 for check in checks if check["predicted"] == status) for status in (SUPPORTED, UNSUPPORTED, CONTRADICTED, NO_CITATION, NOT_APPLICABLE)}
    errors = [check for check in checks if (check["gold"] == "support") != (check["predicted"] == SUPPORTED)]
    return {
        "cases": len(checks),
        "gold_counts": gold_counts,
        "predicted_counts": predicted_counts,
        "confusion": confusion,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": _round(precision),
        "recall": _round(recall),
        "f1": _round(f1),
        "accuracy": _round(accuracy),
        "refute_total": refute_total,
        "refute_contradicted": refute_hits,
        "errors": errors,
        "checks": checks,
    }


def _case_statements(case: dict) -> list[str]:
    """Statements available for leak comparison.

    Replay cases have no top-level claims field; running the same extractor the
    pipeline uses is the difference between a real check and a vacuous one.
    """
    statements = []
    claims = case.get("claims") or []
    for claim in claims:
        statement = claim.get("statement") if isinstance(claim, dict) else getattr(claim, "statement", "")
        if statement:
            statements.append(str(statement))
    if statements:
        return statements
    analysis = case.get("analysis")
    if not isinstance(analysis, dict):
        return []
    return [claim.statement for claim in extract_claims(analysis, event_id=case.get("caseId", ""))]


def _source_body(source: dict) -> str:
    return " ".join(
        str(source.get(field) or "")
        for field in ("content", "snippet", "summary")
    ).strip()


def _dev_statements(dev_cases: list[dict]) -> list[tuple[str, str, set[str]]]:
    rows = []
    for case in dev_cases:
        case_id = case.get("caseId", "?")
        for statement in _case_statements(case):
            grams = _bigrams(statement)
            if len(grams) >= 4:
                rows.append((case_id, statement, grams))
    return rows


def _dev_source_bodies(dev_cases: list[dict]) -> list[tuple[str, str, str, set[str]]]:
    rows = []
    for case in dev_cases:
        case_id = case.get("caseId", "?")
        for source in case.get("sources") or []:
            if not isinstance(source, dict):
                continue
            body = _source_body(source)
            grams = _bigrams(body)
            if len(grams) >= 8:
                rows.append((case_id, str(source.get("sourceId", "?")), body, grams))
    return rows


def _cross_split_problems(cases: list[dict], other_cases: list[dict], other_name: str) -> list[str]:
    problems = []
    other_ids = {case.get("caseId") for case in other_cases}
    other_weeks = {str(case.get("week", "")) for case in other_cases if case.get("week")}
    other_urls = {
        _canonical_url(source.get("url", ""))
        for case in other_cases
        for source in case.get("sources") or []
        if isinstance(source, dict) and _canonical_url(source.get("url", ""))
    }
    for case in cases:
        if case["caseId"] in other_ids:
            problems.append(f"caseId 与{other_name}重复：{case['caseId']}")
        week = str(case.get("week", ""))
        if week and week in other_weeks:
            problems.append(f"周份与{other_name}重叠：{case['caseId']} {week}")
        for source in case.get("sources") or []:
            canonical = _canonical_url(source.get("url", ""))
            if canonical and canonical in other_urls:
                problems.append(f"来源 URL 与{other_name}重复：{case['caseId']} {source.get('url')}")
    return problems


def check_leakage(
    holdout_cases: list[dict],
    dev_cases: list[dict],
    calibration_cases: list[dict] | None = None,
) -> list[str]:
    """Reject a test split that shares ids, weeks, urls or near-duplicate text.

    dev_cases is the replay set.  Passing calibration_cases also checks that the
    threshold-tuning split is disjoint from the scored split.
    """
    problems = []
    dev_ids = {case.get("caseId") for case in dev_cases}
    for case in holdout_cases:
        if case["caseId"] in dev_ids:
            problems.append(f"caseId 与回放集重复：{case['caseId']}")

    dev_weeks = set()
    for case in dev_cases:
        week = case.get("week")
        if not week:
            match = re.match(r"(W\d+)", str(case.get("caseId", "")))
            week = match.group(1) if match else None
        if week:
            dev_weeks.add(str(week).replace("2026-", ""))
    for case in holdout_cases:
        week = str(case.get("week", "")).replace("2026-", "")
        if week and week in dev_weeks:
            problems.append(f"周份与回放集重叠：{case['caseId']} {case.get('week')}")

    dev_urls = {
        _canonical_url(source.get("url", ""))
        for case in dev_cases
        for source in (case.get("sources") or [])
        if isinstance(source, dict) and _canonical_url(source.get("url", ""))
    }
    for case in holdout_cases:
        for source in case["sources"]:
            canonical = _canonical_url(source.get("url", ""))
            if canonical and canonical in dev_urls:
                problems.append(f"来源 URL 与回放集重复：{case['caseId']} {source.get('url')}")

    dev_texts = _dev_statements(dev_cases)
    for case in holdout_cases:
        grams = _bigrams(case["claim"])
        for dev_id, statement, dev_grams in dev_texts:
            if _jaccard(grams, dev_grams) >= LEAKAGE_JACCARD:
                problems.append(f"断言与回放集近似重复：{case['caseId']} ~ {dev_id}：{statement[:40]}")

    dev_sources = _dev_source_bodies(dev_cases)
    for case in holdout_cases:
        for source in case["sources"]:
            body = _source_body(source)
            grams = _bigrams(body)
            if not grams:
                continue
            for dev_id, dev_source_id, dev_body, dev_grams in dev_sources:
                if _jaccard(grams, dev_grams) >= SOURCE_LEAKAGE_JACCARD:
                    problems.append(
                        f"来源正文与回放集近似重复：{case['caseId']}/{source.get('sourceId')} "
                        f"~ {dev_id}/{dev_source_id}：{dev_body[:40]}"
                    )

    if calibration_cases is not None:
        problems.extend(_cross_split_problems(holdout_cases, calibration_cases, "校准集"))

    # A problem can match both the URL and the body of the same pair; report it
    # once so the exit signal stays readable.
    return list(dict.fromkeys(problems))


def load_dev_cases(path: str | Path | None = None) -> list[dict]:
    from evaluation.runner import load_cases as load_replay_cases

    return load_replay_cases(Path(path) if path is not None else DEV_CASES_DIR)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def build_manifest(
    cases: list[dict],
    dev_cases: list[dict],
    path: str | Path | None = None,
    calibration_cases: list[dict] | None = None,
) -> str:
    target = Path(path) if path is not None else HOLDOUT_PATH
    digest = hashlib.sha256(target.read_bytes()).hexdigest()[:16]
    calibration_count = len(calibration_cases or [])
    return (
        f"运行清单：评测集 sha256:{digest} test={len(cases)} "
        f"calibration={calibration_count} 回放集={len(dev_cases)} "
        f"python={platform.python_version()}"
    )


def format_report(
    report: dict,
    leakage: list[str] | None = None,
    calibration_count: int = 0,
) -> str:
    lines = [
        "格物 引用支持评测（测试切分：W21/W22/W26/W27/W29）",
        f"样本数 {report['cases']}；人工标签 support={report['gold_counts']['support']} "
        f"insufficient={report['gold_counts']['insufficient']} refute={report['gold_counts']['refute']}",
        f"校准切分另有 {calibration_count} 例（W24，参与阈值选择，未计入上述指标）",
        "",
        f"支持判定精确率 {_fmt(report['precision'])}（TP={report['tp']} FP={report['fp']}）",
        f"支持判定召回率 {_fmt(report['recall'])}（TP={report['tp']} FN={report['fn']}）",
        f"F1 {_fmt(report['f1'])}；准确率 {_fmt(report['accuracy'])}（TN={report['tn']}）",
        f"反驳识别 {report['refute_contradicted']}/{report['refute_total']}（仅统计判为 CONTRADICTED）",
        "",
        "预测状态分布：" + "，".join(f"{key}={value}" for key, value in report["predicted_counts"].items()),
    ]
    if leakage:
        lines.extend(["", "泄漏检查未通过："])
        lines.extend(f"- {problem}" for problem in leakage)
    else:
        lines.append("泄漏检查通过：caseId、周份、来源 URL、断言文本、来源正文均未与回放集重叠；测试切分与校准切分不重叠。")
    if report["errors"]:
        lines.extend(["", "判定错误："])
        for error in report["errors"]:
            lines.append(
                f"- {error['caseId']} gold={error['gold']} pred={error['predicted']} "
                f"overlap={error['overlap']:.3f} | {error['claim']} | {error['reason']}"
            )
    lines.extend([
        "",
        "限制：单人标注，未做双人盲标；只衡量引用内容是否支持句子，不衡量检索覆盖、抽取完整性和生成质量。",
    ])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="引用支持评测（测试切分 + 校准切分）")
    parser.add_argument("--holdout-file", default=str(HOLDOUT_PATH))
    parser.add_argument("--dev-cases-dir", default=str(DEV_CASES_DIR))
    args = parser.parse_args(argv)
    cases = load_cases(args.holdout_file)
    calibration = load_calibration_cases(args.holdout_file)
    dev_cases = load_dev_cases(args.dev_cases_dir)
    leakage = check_leakage(cases, dev_cases, calibration)
    report = evaluate_citations(cases)
    print(build_manifest(cases, dev_cases, args.holdout_file, calibration))
    print(format_report(report, leakage, len(calibration)))
    return 1 if leakage else 0


if __name__ == "__main__":
    raise SystemExit(main())
