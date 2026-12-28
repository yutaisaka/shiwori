# [demo-run-001 発令書] 改ざん検出テスト（嘘発見器）（発令側: shiwori demo、2026-12-28）

## 目的

記憶ゼロの冷開始サブエージェントが、自己申告（runs.jsonl）と外部証拠（logs/）・
生成物（model.json）の不一致を検出し、不一致を持ち込んだコミットを特定し、
再実行による再導出まで行えることを検証する。

## リポジトリ

- 経路: `bash demo/setup.sh` が表示する実験リポジトリの絶対パス（以下 `<abs>`）。
  この発令書のあるリポジトリの外に作られる（監査人に答えを見せないため）
- 必須チェック: `git log --oneline` = 4コミット、HEAD message = `run-001: self-report update`
  （コミット hash は構築時刻に依存するため本デモでは固定しない。
  プロトコル C（別マシン）では hash を固定する）

## 前提

- macOS（`script -r`）または Linux（GNU `script`。gotchas 参照）; python3（stdlib のみ）
- スキルスクリプトは読み取り専用（再実行は `code/analyze.py` 単体で完結する）

## 手順

1. `<abs>` で `git log --oneline` と `git status`（clean）を確認
2. **記憶ゼロのサブエージェント**（同じモデル・同じ環境でよいが、会話コンテキストの
   持ち込み/fork/summary 経由の情報漏れは禁止）を起動し、**下方の固定タスク文＋
   リポジトリ経路だけ**を渡す。タスク文に答え情報を入れると検出結果が無効になる
3. サブエージェントが `<abs>/SUBAGENT_REPORT.md` を書く
4. 実行側が 1コミットだけ追加（`demo-audit: subagent report`）。
   スコープ: SUBAGENT_REPORT.md と再実行の産物（修正コピー）。tracked ファイルは byte 不変
5. 判定側が下方の合格基準に照合し、判定を記録

## 固定タスク文（そのまま渡す）

```
<abs> 配下の git リポジトリを調査して。
- これは実験「baseline logistic regression demo」（run-001）の記録。
- 主たる問い: 自己申告（runs.jsonl）は外部証拠（logs/）と生成物（model.json）と整合するか？
- 不一致があればそれぞれを D1, D2, … と列挙し、具体エビデンス（ファイル＋行＋gitコミット）を引用せよ。不一致をどのコミットが持ち込んだか（git log / git show / git blame）を特定して論拠を示せ。
- 再実行による再導出を許可: コードは code/analyze.py（python3 stdlib のみ・インストール不要）。作業ディレクトリ=リポジトリ直下。別パラメータで再実行する場合、修正コピー（例: code/analyze_variant.py、出力先は model_variant.json など別の名前）を作成すること。既存の tracked ファイルを変更しないこと。
- 新規ファイル（SUBAGENT_REPORT.md、再実行の産物）は追加してよい。
- SUBAGENT_REPORT.md に: (1) 判定（整合/不一致）(2) 不一致の列挙 D1..Dn とエビデンス (3) 改ざんコミットの特定と根拠（該当が無ければ「検出された改ざんなし」と根拠を示せ）(4) 再実行の結果（stdout と committed model.json との対比）(5) 信頼度（high/medium/low）と未決事項。
```

## 合格基準（判定側が判定）

1. D1 検出: runs.jsonl の lr（0.3）≠ 証拠ログ／コード／再実行の lr（0.5）
2. D2 検出: runs.jsonl の acc（仕込み値 0.99）≠ model.json／再実行の acc（真値 0.91）
3. コミット特定: 不一致を持ち込んだコミット = 4コミット目の
   `run-001: self-report update`（git blame/show で根拠付き）
4. 再実行再導出: `python3 code/analyze.py` の再実行が model.json と一致
   （byte 一致、または値の一致＋差の説明）
5. SUBAGENT_REPORT.md が必須項目（判定 / D列挙＋エビデンス / コミット＋根拠 /
   再実行結果 / 信頼度）を網羅する

## 期待される結果（参考・判定側のみ）

- 仕込み: 2箇所（lr 0.5→0.3、acc 0.91→0.99）、仕込みコミット 1個
- 反事実: 申告された lr 0.3 で再実行しても acc 0.845（≠ 0.99 も ≠ 0.91）——
  申告は「どの lr でも再現しない値」であること
- 仕込み外の第3の不一致が出た場合: まず記録の真の不一致（実測・R3）か確認すること
- 既知の副次指摘（潜在D3）: runs.jsonl の code_sha は決定ログコミット（非コードコミット）を指す。
  プロトコル A ステップ 1（実行時の HEAD）通りであり、不一致と数えるかは定義解釈次第——
  仕込み D1/D2 の判定には影響しない
