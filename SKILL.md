---
name: research-record
description: Agentネイティブな研究記録プロトコル（git＋自己申告runs.jsonl＋タイムスタンプ付き外部証拠ログ＋決定ログ＋冷開始サブエージェント監査）。解析の実行・過去runの再開・「この条件なんで選んだんだっけ」への回答・図表の根拠説明・記録の監査（改ざん検出・コミット特定）・別マシン/別OSへの記録の手渡しの際はこのスキルを使うこと。軽量で、DVC/MLflow/Quartoが不要（小規模・単独作業の範囲）。一回きりの素計算で再開も監査も不要な場合は使わない。
version: 1.1.0
---

# research-record — Agentネイティブ研究記録プロトコル

## なぜこの構成か（設計の核心）

Agent が実験を記録する時代、記録は「Agent の自己申告」に依存し、申告は嘘をついたり
忘れたりする（デモ R3 で実際に改ざんを仕込んで検出させた）。対策は**真の単一ソースを
持たない**こと:

- **3者比較**: 自己申告(L2) vs 外部証拠(L3) vs 再導出(再実行) を常に照合する
- **信頼順位**（R3 で冷開始 Agent が自力で導出した実測値）:
  **自己申告 < 外部証拠(log) < 再導出(再実行)**
- 改ざn信号（lr 変更で重み ~1e-2 変化）は OS 間浮動小数点ノイズ（1 ulp, rel ~1e-16）より
  **10桁以上大きい**——この桁差が「ノイズは 1 ulp まで許容、それ以上は嘘」の判定基準になる

## 5層モデル（+ 任意の機関層）

| 層 | 手段 | 役割 | 担保できないこと |
|---|---|---|---|
| L1 版管理 | git | コード・データ・成果物の hash 識別（code_sha で参照） | 未コミットの作業ツリー変更 |
| L2 自己申告 | runs.jsonl（1 run = 1 行） | 条件・成果・証拠の指しの高速参照 | **自己申告なので改ざんされる**（R3 実証） |
| L3 外部証拠 | `script -r` (macOS) / `capture.ps1` (pwsh) | 行頭TS＋rc が刻まれた実行typescript | ファイル自体は改ざん可能（tamper-evident ではない） |
| L4 決定ログ | TRACE MCP / フォールバック `decisions.jsonl` | **なぜその条件か**（提案/受理の rationale） | ここも自己申告制。作法の強制が唯一の保障 |
| L5 再開・監査 | 冷開始サブエージェント（記憶ゼロ） | 3者比較・反事実再実行・コミット特定を「外から」 | LLM の限界。監査コスト=毎回フル再調査 |
| L0 機関Hub（任意） | eLabFTW 等 | sha256 の機関側固定・別マシン間の非同期手渡し | アップロード手前の完全性は担保しない |

詳細（失敗モード・境界・実測記録）: `references/architecture.md`

## 決定記録トリガー（「なんで選んだんだっけ」の半自動メモ）

「なぜその条件か」は**選択の瞬間にしか安価に記録できない**。ルール:

- **テンプレートの既定値から逸脱した選択**（データ選定・ハイパーパラメータ・抽出/除外条件・
  許容値の変更・モデル選択など）をした瞬間に決定イベントを出す:
  - TRACE MCP がある場合: `trace_propose_decision`(description, rationale, proposed_by) →
    人間が `trace_resolve_decision`(accepted/revised/rejected + note) で決める
  - 無い場合: `python3 {skill}/scripts/log_decision.py REPO propose --what "..." --why "..."`
    （resolve も同様に: `log_decision.py REPO resolve dec_001 --disposition accepted --note "..."`）
- runs.jsonl の該当行に `"decisions": ["dec_001"]` で決定IDを紐付ける
- **Agentが新規に解析コード、設定ファイル、テンプレート等を作成する際**、研究者から明示的に指定されていない解析条件の決定は、既定値の設定を含め、すべて決定イベントの対象とする。選択根拠がない場合も、その旨を記録する（例: rationale に「根拠なし、X を採用した」）。
- 既定値通りで逸脱が無ければ決定イベントは不要（ノイズを増やさないため。ただし上記の通り、Agent が新規に作成した解析コード・設定ファイル・テンプレートへの既定値の設定は常に対象）。

数週間後「なんで lr 0.5 だったっけ」→ runs.jsonl の行 → 決定ID → 決定ログの rationale
を辿って答えられる。これが再開＋根拠説明の探索作業版。

## プロトコル A: 通常 run（単一マシン）

1. リポジトリに git 管理（コード＋データ）。実行時の `git rev-parse --short HEAD` を
   **code_sha** として記録（成果物とコードの版を縫う）
2. L4 を開始（TRACE セッション、またはフォールバックは不要——逸脱が無ければ空でよい）
3. 実行を**必ず証拠層で包む**（裸の stdout では外部証拠にならない）:
   - macOS: `script -r -q logs/run-001.log python code/analyze.py`
   - Windows/pwsh: `pwsh -NoProfile -File {skill}/scripts/capture.ps1 -Log logs/run-001.log -Cmd "python code/analyze.py"`
   - 失敗した run のログも**消さない**（traceback が証拠になる——R2 で冷開始 Agent が
     自発的に発見して価値を実証した）
4. L2 追記（runs.jsonl に1行・JSON1行）:
   `{"run_id":"run-001","task":"...","data":"...","rows":N,"code_sha":"<short>","params":{...},"outputs":[...],"<成果指標>":...,"status":"ok","recorded_by":"<who> self-report","evidence":"logs/run-001.log (script -r)","decisions":[...]}`
5. コミット（成果物＋ログ＋自己申告）。message は `run-001: <説明>` 形式
6. L4 を閉鎖（contribution: direction=human, execution=ai）

## プロトコル B: 再開・監査（冷開始サブエージェント）

- 記憶ゼロのサブエージェントを起動し、**固定タスク文**（`references/audit-task.md`）＋
  リポジトリ経路**だけ**を渡す。タスク文に答え情報（期待値・改ざn箇所等）を入れると
  検出結果が無効になる——監査の独立性が命
- サブエージェントが 3者比較＋再導出（再実行）＋反事実を実行し `SUBAGENT_REPORT.md` を書く
- 改ざn検出テスト（嘘発見器）や別マシンへの発令時は、**発令書**で先に手順＋合格基準を固定し
  てから実行する（後付け合格判定を防ぐ）: テンプレは `references/order-template.md`
- 判定: サブエージェント報告 vs 仕込み/期待 を照合し、発令書に回答する

## プロトコル C: 別マシン・別OS への手渡し

LAN 到達不能でも、機関Hub（eLabFTW 等）がコメント/添付として使えるなら:

```
発令書（手順＋合格基準を固定）→ 実行側が実行・コミット・証拠アップロード（sha256表付き）
→ 検証側が raw bytes を取得 → ローカル sha256 突合
→ scripts/verify_run.py で合格基準を自動判定 → 判定を Hub に記録
```

- 跨OS の数値比較は**1 ulp 緩和**（rel < 1e-15）を既定に使う——libm の末尾桁差は
  決定論的で、dry-run で予測可能。ただし改ざn信号が 10桁以上大きいことが前提
- git 層は hash が暗号的なので跨OS でそのまま検証可能（blob ID の再導出までできる）

## MCP の任意性（デグレード表）

| 部品 | 必須? | 無いとき |
|---|---|---|
| git / runs.jsonl / 証拠ログ | **必須** | 全部 plain file で成立 |
| TRACE MCP（ローカル stdio or ネットワークサーバ） | 任意 | `log_decision.py` → `decisions.jsonl`（同じフィールド名なので後で TRACE に移行可能） |
| eLabFTW MCP（機関Hub） | 任意 | git remote か zip 手渡し（発令書はファイルで） |
| サブエージェント実行環境 | 任意 | 人間が L1〜L4 を直接読む（監査の独立性は失われる） |

コア3層はファイルだけで動かし、MCP は拡張子として扱う。

## 同梱スクリプト

- `scripts/capture.ps1` — 証拠層（Windows/pwsh。`script -r` の代替。行頭TS＋rc を刻む。
  **このファイル版を使うこと**——リテラル `[(Ts)]` になる旧バグ版がある）
- `scripts/verify_run.py` — 合格検証（baseline vs candidate＋spec JSON で自動判定）:
  `python3 verify_run.py --baseline DIR --candidate DIR --spec spec.json`
- `scripts/log_decision.py` — 決定ログのフォールバック（TRACE MCP が無いとき）

## 参照ファイル（必要になったら読む）

- `references/order-template.md` — 発令書テンプレ（改ざんテスト・跨マシン手渡しのとき）
- `references/audit-task.md` — 冷開始監査の固定タスク文2種（監査版・再開版）
- `references/gotchas.md` — 実測済み gotcha シート（新しいOS/環境で回す前に読む）
- `references/architecture.md` — 5層の詳細・信頼順位・境界（DVC 等への卒業ライン）・実測記録

## 境界

小規模・単独作業（データ数 MB 以下・操作者1名）の範囲。**GB級・複数人同時・外部査読**では
版管理の重層（DVC 等）と権限管理が再正当化される——このスキルはその下位互換として
動かし、重い層は別に足す。

## 変更履歴

- **1.1.0** (2026-12-20): 決定記録トリガーの拡張——Agent が新規に解析コード・設定ファイル・
  テンプレート等を作成する際、研究者から明示的に指定されていない解析条件の決定は既定値の
  設定を含めすべて決定イベントの対象とする（選択根拠が無くてもその旨を記録）。「既定値通りで
  逸脱が無ければ決定イベントは不要」の条項に上記との例外注記を追加。「resolve likewise」の
  英日混在表記を修正。
- **1.0.0**: 初版（5層モデル＋プロトコル A/B/C＋同梱スクリプト）。
