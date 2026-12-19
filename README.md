**Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# Dianalyze — Weekly Hotspot Evidence And Analysis

[![Tests](https://img.shields.io/badge/tests-pytest-green)](https://github.com/dreamnight16/weekly-hotspot/actions)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)

Collects weekly hotspot material, builds an evidence dossier **before** analysis, and can optionally run a five-phase dialectical/empirical pipeline. The evidence-only path produces JSON and Markdown from fetched or cached sources without a model provider. When analysis is enabled, claims are typed and risk-scored, reviewer decisions are applied to the text, and a deterministic publication gate decides whether the result may be published.

![Evidence pipeline and evaluation splits](docs/evaluation-flow.svg)

*Data flow as implemented. Counts and scores come from the committed fixtures; this is a technical chart, not a product screenshot.*

![Dianalyze web home at 1440×900 (desktop)](docs/screenshots/dndl4/home-1440.png)

![Dianalyze web issue page at 1440×900 (desktop)](docs/screenshots/dndl4/week-1440.png)

![Dianalyze web home at 390×844 (mobile)](docs/screenshots/dndl4/home-390.png)

*Dianalyze web build on DNDL 4.0, issue 2026-W51: home and issue detail at 1440×900, home at 390×844. Captured from the local Astro build of this commit. The mobile image is a real 390 px viewport, not a scaled desktop screenshot.*

## Architecture

```
Weibo / Zhihu / Hacker News
  ↓ Phase 0: scrape + deduplicate + cache fallback
  ↓ Phase 0.5: evidence dossiers (sources, snippets, claims)
  ↓ Phases 1-5: dialectical analysis + empirical checks (optional LLM)
  ↓ Claim typing → revision (KEEP / QUALIFY / REWRITE / REMOVE)
  ↓ Publication gate: ALLOW / DEGRADE / BLOCK
Output → JSON + Markdown → Blog-mizuki; weekly data → Astro site
```

## Project Structure

```
weekly-cli/              # Python CLI pipeline
  main.py                # Orchestrator, Phase 0-5 plus Phase 0.5 evidence
  config.py              # Environment config + path safety
  schema.py              # Pydantic v2 models (sources, claims, issues)
  merger.py              # Merges dialectical and empirical phase output
  quality.py             # Publication gate, claim references, citation checks
  search.py              # DuckDuckGo + Bing search with deduplication

  scraper/               # Hot-topic scraping and cache fallback
  evidence/              # Fact layer, runs before analysis
    sources.py           #   Source records, page fetch, republication detection
    claims.py            #   Claim typing, risk classification, hedging
    collector.py         #   Query expansion, retrieval, dossier assembly
    store.py             #   Dossier cache keyed on content fingerprints
    citation.py          #   Deterministic claim-to-source support checks
  dialectical/           # grasping, contradiction, unfolding, positioning, practice
  empirical/             # verifier, adversary, causal, connections, quantitative, scenarios
  narrative/             # article generation + revision application
  tracking/events.py     # Stable event ids, clustering, cross-week revision
  evaluation/
    runner.py            #   Replay set (66 cases, CI gate)
    holdout.py           #   Citation holdout set + leakage checks
    metrics.py           #   Replay metrics
    cases/               #   Replay cases mined from historical weekly output
    holdout/             #   Independent citation cases from W21-W29
  prompts/               # Externalized LLM prompt templates
  tests/                 # Unit and integration tests
  test_config.py test_main.py test_search.py

web/                     # Static Astro site
  src/pages/             #   Week list, week detail, method and quality pages
  src/components/        #   .astro components
  src/data/weekly/       #   Weekly JSON consumed by the site
  src/lib/weeks.ts       #   Data loading and typing
```

### The evidence chain

Retrieval happens before analysis, and every key assertion carries a type, a verification status, and evidence ids. An inference about intent may be published only as a hypothesis; reviewer verdicts are applied to the text rather than merely reported. The publication gate blocks dangling references and residual high-risk claims, and degrades output when citations do not support their assertions. See [docs/dianalyze-v3-evidence-layer.md](docs/dianalyze-v3-evidence-layer.md).

## Evaluation

Three splits are kept separate. None is a real-world benchmark:

- **Replay set:** 66 fixed cases mined from historical weekly output (62 seeded, 4 constructed). It guards against rule regressions and is not used to estimate accuracy on new topics.
- **Citation test split:** 31 cases from W21/W22/W26/W27/W29. One annotator labeled each case as `support`, `insufficient`, or `refute` against the cited sources. It is scored and was not used to choose the citation threshold.
- **Citation calibration split:** 6 cases from W24. The citation-overlap threshold was checked on that event, so these cases stay in the fixture but are excluded from scoring. They are not evidence of generalization.

Current results:

| Metric | Value |
|---|---|
| Replay: unsupported fact rate | 0.939 |
| Replay: unfounded attribution rate | 0.000 |
| Replay: high-risk evidence coverage | n/a (all 66 cases have no high-risk claim after revision) |
| Replay: severe-error interception rate | 0.727 |
| Replay: analysis retention | 0.979 |
| Test-split citation precision | 0.773 (17 / 22 predicted supported) |
| Test-split citation recall | 0.895 (17 / 19 gold support) |
| Test-split F1 / accuracy | 0.829 / 0.774 (24 / 31) |
| Test-split refutation detection | 1 / 3 |

Coverage returning `n/a` instead of 1.0 is deliberate: an empty high-risk set is not evidence that the analysis is grounded. Earlier 37-case holdout numbers included W24, the week used to check the threshold; they are withdrawn. The scored test split is 31 cases from five weeks, singly annotated. The checker is lexical (character-bigram overlap plus numeric and negation checks), so it misses paraphrase and can be fooled by reporting verbs. Seven errors and the 6-case calibration split are listed in [docs/evaluation-protocol.md](docs/evaluation-protocol.md).

## Usage

### Manual

```bash
# Optional: enables the analysis phases
export DEEPSEEK_API_KEY=sk-your-key
export BLOG_CONTENT_DIR="$HOME/Documents/Blog-mizuki/src/content/weekly"

python -m pip install -r weekly-cli/requirements.txt
cd weekly-cli && python main.py
```

The evidence-only path works without `DEEPSEEK_API_KEY`; model analysis additionally needs `weekly-cli/requirements-llm.txt`.

### Web site

```bash
cd web
npm ci
npm run build
npm run preview
```

### Tests and evaluation

```bash
python -m pytest -q

# Replay set; exits non-zero when a case violates the rules
python weekly-cli/evaluation/runner.py

# Citation holdout; exits non-zero when leakage against the replay set is found
python weekly-cli/evaluation/holdout.py
```

### Automated run

`.github/workflows/weekly-analysis.yml` runs weekly and writes the result to Blog-mizuki. Optional GitHub Secrets: `DEEPSEEK_API_KEY`, `BLOG_PAT`. If `BLOG_PAT` is missing or cannot read `Blog-mizuki`, the blog push is skipped and the web data is still committed.

## Tech Stack

- **Core:** Python 3.11+, Pydantic v2, httpx, ddgs, pinned chinese-scraper-utils
- **Optional analysis:** DeepSeek API (`deepseek-v4-pro` for dialectical phases, `deepseek-v4-flash` for empirical phases) through the OpenAI SDK
- **Web:** Astro ^7.3.7, TypeScript ^7.0.2, static `.astro` components; no client-side framework; DNDL 4.0 fixed layer vendored under `web/public/vendor/dndl4/`, page styles use semantic tokens only
- **Storage:** JSON files in the repository; no database

## Limitations

- The citation checker is deterministic and lexical. It does not prove semantic entailment and should not be read as a fact-checking system.
- The holdout covers citation support only. Retrieval coverage, claim extraction completeness, and generated prose quality are not measured.
- The 66-case replay set is tuned material. Its metrics describe rule behavior on known output, not performance on unseen topics.
- The scored citation test split has 31 cases and a single annotator; the 6 W24 calibration cases are not scored. Precision and recall have wide uncertainty, and refutation detection is weak.
- Model analysis requires an API key. Tests do not call a live model or a paid API.

## Related

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — Shared utilities used by this project
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — Weekly reports published at dreamnight.net.cn

---

<div align="center">

**Language / 语言 / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>
