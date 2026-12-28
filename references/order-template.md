# 発令書テンプレ（research-record）

別マシン・別OS への実行を命じるとき、**実行する前に**このテンプレで手順＋合格基準を
固定して発令する（eLabFTW のコメント、またはファイル）。後付けの合格判定を防ぐのが目的。

`{{ }}` を埋めて使う。合格基準に入る「仕込み情報」（嘘の場所・期待値）は**判定側だけが知る**——
実行側への手順文と、判定側だけの基準表を分ける。

---

```markdown
[{{run-id}} 発令書] {{タイトル}}（{{発令側}}、{{日付}}）

## 目的
{{何を検証するのか。検証の主張を1段落で。}}

## リポジトリ
- 添付 `{{zip名}}`（upload #{{id}}、{{size}} B、sha256 `{{hash}}`）
- `{{展開先パス}}` に展開
- 必須チェック: `git log --oneline` = {{N}}コミット、HEAD = `{{full-hash}}`（{{履歴一覧}}）

## 前提
{{OS/ランタイム/必要なスクリプト。証拠層スクリプト（capture.ps1 等）の所在を明記。}}

## 手順
1. zip 展開 → git log / HEAD 検証（{{必須チェック値}}）・`git status` clean
2. TRACE セッション開始: project `{{project}}`、description "{{...}}"、
   participants（human: {{名}} / ai: {{名}}）、tags [{{tags}}]
3. {{通常runなら: 実行を capture.ps1 で包んで logs/{{run-id}}.log を作る。
   監査runなら: 冷開始サブエージェントを起動し、下方の固定タスク文をそのまま渡す。
   タスク文に答え情報を入れると検出結果が無効になる。}}
4. TRACE に contribution を記録: direction=human、execution=ai、snippet=タスク文
5. コミット（新規**1つだけ**）:
   - message: `{{run-id}}: {{説明}}`
   - スコープ: {{追記・追加ファイルの一覧}}
   - **証拠としての元ファイルは byte 不変**（上書きした tracked ファイルは git restore）
   - 自己申告行（runs.jsonl 追記）: `{{JSONテンプレ}}`
6. `git-evidence-{{suffix}}.txt` 作成: git log --oneline / rev-parse HEAD / status /
   show --stat HEAD ＋ 作業ツリーの sha256（40桁hex の blob ID は「blob id」とラベル）
7. アップロード（{{N}}件、sha256 表付き）: {{ファイル一覧}}
8. 完了報告: このコメントに返信（{{参考例}} と同じ形式）

## 合格基準（{{判定側}}が判定）
{{番号付き基準。各項は機械判定できる形にする:
  1. git: 元コミット hash 不変 ＋ 新コミット恰好 N 個
  2. 外部証拠: 期待 stdout 行（行頭TS＋rc=0）
  3. 自己申告⇔証拠: 不一致ゼロ・元行 byte 不変・追記 N 行のみ
  4. 値: 期待値との一致 or 1 ulp 緩和（rel < 1e-15）
  5. byte差: CRLF（＋説明可能な数値桁）のみ
  6. TRACE: セッション閉鎖済み
  7. Hub: uploads N 件・sha256 表と一致・リードバック成功}}

## 既知の Gotcha
- eLabFTW curl: `--http1.1` 必須、401 なら同一操作を1回リトライ
- capture.ps1 は**ファイル版**を使う（リテラル `[(Ts)]` になる旧バグ版ではない）
- git autocrlf: 作業ツリー CRLF はコミット時 LF 正規化（blob ID は 40桁hex=SHA-1）
- {{環境固有}}

## 期待される結果（参考・判定側のみ）
{{過去の同種 run の実績・期待値。実行側が見てよい内容か注意。}}
```

---

## 埋め方の例（R-W1 / R-W2 の実例）

- 実例1（通常run・跨OS）: eLabFTW 9683 コメント #489（R-W1 発令書）
- 実例2（監査run・嘘発見器）: `~/src/trace-demo/RW2_ORDER.md`（= eLabFTW #492）
- 検証側の実装例: `~/src/trace-demo/verify_r-w1.py`（汎用化: `scripts/verify_run.py`）
