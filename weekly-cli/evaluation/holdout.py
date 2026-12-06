"""Held-out evaluation for citation support judgments.

The replay set in evaluation/cases was used to tune the lexer thresholds, so it
cannot measure how often citations actually support their sentences. This
fixture comes from weeks that never entered that set (W21-W29). Labels are
single-annotator readings of the cited source text, not a second blind
annotation; treat the numbers as a lower bound with known label noise.
"""
from __future__ import annotations

import hashlib
import json
import platform
import re
import sys
from pathlib import Path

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
from schema import ClaimRecord, SourceRecord

HOLDOUT_PATH = Path(__file__).resolve().parent / "holdout" / "citation_cases.json"
DEV_CASES_DIR = Path(__file__).resolve().parent / "cases"
GOLD_LABELS = ("support", "insufficient", "refute")
LEAKAGE_JACCARD = 0.8

_NON_WORD = re.compile(r"[^0-9a-zA-Z\u4e00-\u9fff]+")


def _bigrams(text: str) -> set[str]:
    compact = _NON_WORD.sub("", (text or "").lower())
    return {compact[i : i + 2] for i in range(len(compact) - 1)}


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_cases(path: str | Path | None = None) -> list[dict]:
    target = Path(path) if path is not None else HOLDOUT_PATH
    payload = json.loads(target.read_text(encoding="utf-8"))
    cases = payload["cases"] if isinstance(payload, dict) else payload
    seen = set()
    for case in cases:
        missing = [key for key in ("caseId", "claim", "sources", "citedSourceIds", "gold") if key not in case]
        if missing:
            raise ValueError(f"{case.get('caseId', '?')} 缺少字段 {missing}")
        if case["gold"] not in GOLD_LABELS:
            raise ValueError(f"{case['caseId']} 的 gold 标签非法：{case['gold']}")
        if case["caseId"] in seen:
            raise ValueError(f"重复的 caseId：{case['caseId']}")
        seen.add(case["caseId"])
    return cases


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


def check_leakage(holdout_cases: list[dict], dev_cases: list[dict]) -> list[str]:
    """Reject a holdout that shares ids, weeks, urls or near-identical claims."""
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
        source.get("url")
        for case in dev_cases
        for source in (case.get("sources") or [])
        if isinstance(source, dict) and source.get("url")
    }
    for case in holdout_cases:
        for source in case["sources"]:
            if source.get("url") and source["url"] in dev_urls:
                problems.append(f"来源 URL 与回放集重复：{case['caseId']} {source['url']}")

    dev_texts = []
    for case in dev_cases:
        for claim in case.get("claims") or []:
            statement = claim.get("statement") if isinstance(claim, dict) else getattr(claim, "statement", "")
            if statement:
                dev_texts.append((case.get("caseId", "?"), statement, _bigrams(statement)))
    for case in holdout_cases:
        grams = _bigrams(case["claim"])
        for dev_id, statement, dev_grams in dev_texts:
            if _jaccard(grams, dev_grams) >= LEAKAGE_JACCARD:
                problems.append(f"断言与回放集近似重复：{case['caseId']} ~ {dev_id}：{statement[:40]}")
    return problems


def load_dev_cases(path: str | Path | None = None) -> list[dict]:
    from evaluation.runner import load_cases as load_replay_cases

    return load_replay_cases(Path(path) if path is not None else DEV_CASES_DIR)


def _fmt(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.3f}"


def build_manifest(cases: list[dict], dev_cases: list[dict], path: str | Path | None = None) -> str:
    target = Path(path) if path is not None else HOLDOUT_PATH
    digest = hashlib.sha256(target.read_bytes()).hexdigest()[:16]
    return (
        f"运行清单：留出集 sha256:{digest} cases={len(cases)} "
        f"回放集={len(dev_cases)} python={platform.python_version()}"
    )


def format_report(report: dict, leakage: list[str] | None = None) -> str:
    lines = [
        "格物 引用支持留出评测（W21-W29，未参与回放集调参）",
        f"样本数 {report['cases']}；人工标签 support={report['gold_counts']['support']} "
        f"insufficient={report['gold_counts']['insufficient']} refute={report['gold_counts']['refute']}",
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
        lines.append("泄漏检查通过：caseId、周份、来源 URL、断言文本均未与回放集重叠。")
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

    parser = argparse.ArgumentParser(description="引用支持留出评测")
    parser.add_argument("--holdout-file", default=str(HOLDOUT_PATH))
    parser.add_argument("--dev-cases-dir", default=str(DEV_CASES_DIR))
    args = parser.parse_args(argv)
    cases = load_cases(args.holdout_file)
    dev_cases = load_dev_cases(args.dev_cases_dir)
    leakage = check_leakage(cases, dev_cases)
    report = evaluate_citations(cases)
    print(build_manifest(cases, dev_cases, args.holdout_file))
    print(format_report(report, leakage))
    return 1 if leakage else 0


if __name__ == "__main__":
    raise SystemExit(main())
