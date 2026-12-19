**言語 / Language:** [English](README.md) | [简体中文](README.zh-CN.md) | [繁體中文](README.zh-Hant.md) | [日本語](README.ja.md)

# 格物（Dianalyze）— 週次ホットスポットと証拠分析

[![Tests](https://img.shields.io/badge/tests-pytest-green)](https://github.com/dreamnight16/weekly-hotspot/actions)
[![Python](https://img.shields.io/badge/python-3.11+-blue)](https://www.python.org/)

週次のホットスポット素材を収集し、分析の前に証拠ドシエを構築します。必要に応じて五段階の弁証法・実証パイプラインを実行できます。証拠のみの経路では、モデルなしで取得済みまたはキャッシュ済みの情報源から JSON と Markdown を生成します。分析を有効にすると、主張を分類してリスクを評価し、レビュー結果を本文に反映し、最後に決定的な公開ゲートが公開可否を判定します。

![証拠パイプラインと評価分割](docs/evaluation-flow.svg)

*現在の実装に基づくデータフロー。件数とスコアはリポジトリ内の fixture によるものです。製品のスクリーンショットではなく、技術図です。*

![Dianalyze Web ホーム、1440×900 デスクトップ](docs/screenshots/dndl4/home-1440.png)

![Dianalyze Web 号ページ、1440×900 デスクトップ](docs/screenshots/dndl4/week-1440.png)

![Dianalyze Web ホーム、390×844 モバイル](docs/screenshots/dndl4/home-390.png)

*Dianalyze Web ビルド（DNDL 4.0）、2026-W51：デスクトップはホームと号ページ 1440×900、モバイルはホーム 390×844。このコミットのローカル Astro ビルドから撮影。モバイル画像は 390 px の実ビューポートで、デスクトップ画像の縮小ではない。*

## アーキテクチャ

```
Weibo / Zhihu / Hacker News
  ↓ Phase 0：取得 + 重複排除 + キャッシュフォールバック
  ↓ Phase 0.5：証拠ドシエ（情報源、スニペット、主張）
  ↓ Phase 1-5：弁証法分析 + 実証チェック（任意のモデル）
  ↓ 主張の分類 → 修正（KEEP / QUALIFY / REWRITE / REMOVE）
  ↓ 公開ゲート：ALLOW / DEGRADE / BLOCK
出力 → JSON + Markdown → Blog-mizuki；週次データ → Astro サイト
```

## プロジェクト構成

```
weekly-cli/              # Python CLI パイプライン
  main.py                # オーケストレーター、Phase 0-5 と Phase 0.5 証拠構築
  config.py              # 環境変数設定 + パス安全性
  schema.py              # Pydantic v2 モデル（情報源、主張、週報）
  merger.py              # 弁証法と実証フェーズの出力を統合
  quality.py             # 公開ゲート、引用の存在確認、引用支持チェック
  search.py              # DuckDuckGo + Bing 検索と重複排除

  scraper/               # ホットトピック取得とキャッシュフォールバック
  evidence/              # 事実層。分析より前に実行
    sources.py           #   情報源レコード、ページ取得、転載検出
    claims.py            #   主張の分類、リスク評価、ヘッジ
    collector.py         #   クエリ拡張、検索、ドシエ組み立て
    store.py             #   内容フィンガープリント別のドシエキャッシュ
    citation.py          #   決定的な主張—情報源の支持チェック
  dialectical/           # grasping、contradiction、unfolding、positioning、practice
  empirical/             # verifier、adversary、causal、connections、quantitative、scenarios
  narrative/             # 記事生成と修正の適用
  tracking/events.py     # 安定したイベント ID、クラスタリング、週をまたぐ修正
  evaluation/
    runner.py            #   リプレイセット（66 例、CI ゲート）
    holdout.py           #   引用ホールドアウトセット + リーク検査
    metrics.py           #   リプレイ指標
    cases/               #   過去の週報出力から抽出したリプレイ事例
    holdout/             #   W21-W29 の独立した引用事例
  prompts/               # 外部化した LLM プロンプトテンプレート
  tests/                 # 単体・統合テスト
  test_config.py test_main.py test_search.py

web/                     # Astro 静的サイト
  src/pages/             #   週一覧、週詳細、方法ページ、評価ページ
  src/components/        #   .astro コンポーネント
  src/data/weekly/       #   サイトが読む週次 JSON
  src/lib/weeks.ts       #   データ読み込みと型
```

### 証拠チェーン

検索は分析より前に実行され、主要な主張には種類、検証状態、証拠 ID が付きます。意図についての推論は仮説としてのみ公開できます。レビュー結果はレポートに表示するだけでなく本文に適用されます。公開ゲートは 参照切れと残留する高リスク主張を阻止し、引用が主張を支持しない場合は出力を降格します。詳細は [docs/dianalyze-v3-evidence-layer.md](docs/dianalyze-v3-evidence-layer.md) を参照してください。

## 評価

三つの分割は分離して維持しており、いずれも実世界のベンチマークではありません。

- **リプレイセット**：過去の週報出力から抽出した固定 66 事例（seed 62、構築 4）。ルールの回帰を防ぐためのもので、新しい話題での精度推定には使いません。
- **引用テスト分割**：W21/W22/W26/W27/W29 の 31 事例。各事例を一人のアノテータが引用した情報源と照合し、`support`、`insufficient`、`refute` のいずれかにラベル付けしました。指標に計上し、引用閾値の選択には使っていません。
- **引用キャリブレーション分割**：W24 の 6 事例。引用重複の閾値をこのイベントで確認したため、fixture には残しますが採点から除外します。汎化の証拠にはなりません。

現在の結果：

| 指標 | 値 |
|---|---|
| リプレイ：根拠なし事実主張率 | 0.939 |
| リプレイ：誤った動機帰属率 | 0.000 |
| リプレイ：高リスク主張の証拠カバレッジ | n/a（66 例すべて修正後に高リスク主張なし） |
| リプレイ：重大エラー阻止率 | 0.727 |
| リプレイ：有効分析の保持率 | 0.979 |
| テスト分割：引用支持の適合率 | 0.773（17 / 支持と予測 22） |
| テスト分割：引用支持の再現率 | 0.895（17 / 正解 support 19） |
| テスト分割：F1 / 正解率 | 0.829 / 0.774（24 / 31） |
| テスト分割：反駁の検出 | 1 / 3 |

カバレッジが 1.0 ではなく `n/a` を返すのは意図的です。高リスク集合が空であることは、分析に根拠がある証明にはなりません。以前の 37 事例の数値は、閾値の確認に使った W24 を含んでいたため撤回します。採点対象のテスト分割は五つの週の 31 事例で、単一アノテータです。チェッカーは字句的（文字バイグラムの重なりに数値と否定の検査を加える）で、言い換えを見逃し、伝聞動詞に影響されます。7 件の誤りと 6 事例のキャリブレーション分割は [docs/evaluation-protocol.md](docs/evaluation-protocol.md) に記載しています。

## 使い方

### 手動実行

```bash
# 任意：分析フェーズを有効にする
export DEEPSEEK_API_KEY=sk-your-key
export BLOG_CONTENT_DIR="$HOME/Documents/Blog-mizuki/src/content/weekly"

python -m pip install -r weekly-cli/requirements.txt
cd weekly-cli && python main.py
```

証拠のみの経路には `DEEPSEEK_API_KEY` は不要です。モデル分析には `weekly-cli/requirements-llm.txt` も必要です。

### サイト

```bash
cd web
npm ci
npm run build
npm run preview
```

### テストと評価

```bash
python -m pytest -q

# リプレイセット。事例がルールに違反すると終了コード非ゼロ
python weekly-cli/evaluation/runner.py

# 引用ホールドアウト。リプレイセットとのリークがあると終了コード非ゼロ
python weekly-cli/evaluation/holdout.py
```

### 自動実行

`.github/workflows/weekly-analysis.yml` が毎週実行され、結果を Blog-mizuki に書き込みます。任意の GitHub Secrets：`DEEPSEEK_API_KEY`、`BLOG_PAT`。`BLOG_PAT` が無い、または `Blog-mizuki` を読めない場合はブログへのプッシュをスキップし、Web データは引き続きコミットします。

## 技術スタック

- **コア**：Python 3.11+、Pydantic v2、httpx、ddgs、コミット固定の chinese-scraper-utils
- **任意の分析**：OpenAI SDK 経由の DeepSeek API（弁証法フェーズは `deepseek-v4-pro`、実証フェーズは `deepseek-v4-flash`）
- **フロントエンド**：Astro ^7.3.7、TypeScript ^7.0.2、静的 `.astro` コンポーネント。クライアント側フレームワークなし。画面はリポジトリ同梱の DNDL 4.0 固定レイヤー（`web/public/vendor/dndl4/`）を使用し、ページスタイルはセマンティックトークンのみを消費
- **保存**：リポジトリ内の JSON ファイル。データベースなし

## 制約

- 引用チェッカーは決定的な字句検査であり、意味的含意を証明しません。ファクトチェックシステムとして扱えません。
- ホールドアウトは引用支持のみを測ります。検索カバレッジ、主張抽出の完全性、生成文の品質は測りません。
- 66 例のリプレイセットは調整済みの材料です。指標は既知の出力に対するルールの挙動を示すもので、未知の話題での性能ではありません。
- 採点対象の引用テスト分割は 31 事例、単一アノテータです。W24 の 6 事例はキャリブレーション用で採点しません。適合率と再現率の不確実性は大きく、反駁の検出は弱いままです。
- モデル分析には API キーが必要です。テストはオンラインモデルや有料 API を呼びません。

## 関連プロジェクト

- [chinese-scraper-utils](https://github.com/dreamnight16/chinese-scraper-utils) — 本プロジェクトが使う共通ユーティリティ
- [Blog-mizuki](https://github.com/dreamnight16/Blog-mizuki) — 週次レポートは dreamnight.net.cn で公開

---

<div align="center">

**Language / 语言 / 言語**

[**English**](README.md) | [**简体中文**](README.zh-CN.md) | [**繁體中文**](README.zh-Hant.md) | [**日本語**](README.ja.md)

</div>
