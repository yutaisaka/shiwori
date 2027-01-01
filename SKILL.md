---
name: shiwori
description: SHIWORI（しをり）— Agentネイティブな研究記録プロトコル（git＋自己申告runs.jsonl＋タイムスタンプ付き外部証拠ログ＋決定ログ＋冷開始サブエージェント監査）。解析手法の設計・解析コードや設定ファイルの新規作成、解析の実行・過去runの再開・「この条件なんで選んだんだっけ」への回答・図表の根拠説明・記録の監査（改ざん検出・コミット特定）・別マシン/別OSへの記録の手渡しの際はこのスキルを使うこと。軽量で、DVC/MLflow/Quartoが不要（小規模・単独作業の範囲）。一回きりの素計算で再開も監査も不要な場合は使わない。
version: 1.7.0
---

# SHIWORI（しをり）

**Structured History of Investigations With Observations, Rationales and Iterations**

*〜まだ見ぬ花を、尋ねるために。〜*
（西行法師「吉野山 去年のしをりの 道かへて まだ見ぬかたの 花を尋ねむ」『新古今和歌集』）

- **栞**（本の栞）= 記録の現在位置: runs.jsonl ＋ git で「どこまで来ているか」が即座に分かる
- **枝折**（道しるべの枝折）= 辿った道の痕: 証拠ログ＋git 履歴に刻まれた TS・rc・コミット
- **しおり**（ガイドのしおり）= 戻ってくるための案内: 冷開始サブエージェント（記憶ゼロ）でも
  固定タスク文＋記録だけで再開・監査できる

## なぜこの構成か（設計の核心）

Agent が実験を記録する時代、記録は「Agent の自己申告」に依存し、申告は嘘をついたり
忘れたりする（デモ R3 で実際に改ざんを仕込んで検出させた）。対策は**真の単一ソースを
持たない**こと:

- **3者比較**: 自己申告(L2) vs 外部証拠(L3) vs 再導出(再実行) を常に照合する
- **信頼順位**（R3 で冷開始 Agent が自力で導出した実測値）:
  **自己申告 < 外部証拠(log) < 再導出(再実行)**
- 改ざん信号（lr 変更で重み ~1e-2 変化）は OS 間浮動小数点ノイズ（1 ulp, rel ~1e-16）より
  **10桁以上大きい**——この桁差が「ノイズは 1 ulp まで許容、それ以上は嘘」の判定基準になる

## 5層モデル（+ 任意の機関層）

| 層 | 手段 | 役割 | 担保できないこと |
|---|---|---|---|
| L1 版管理 | git | コード・データ・成果物の hash 識別（code_sha で参照） | 未コミットの作業ツリー変更 |
| L2 自己申告 | runs.jsonl（1 run = 1 行） | 条件・成果・証拠の指しの高速参照 | **自己申告なので改ざんされる**（R3 実証） |
| L3 外部証拠 | `script -r` (macOS) / `capture.sh` (Linux) / `capture.ps1` (pwsh) | 実行transcript（macOS: 書き込み毎のバイナリTS、`-p -T` で再生。Linux/Windows: ヘッダ/フッタまたは trailer に TS＋rc） | ファイル自体は改ざん可能（tamper-evident ではない） |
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
- **既存の解析条件を変更せずに使用する場合でも**、解析目的・対象データ・適用範囲または実行規模が
  従前の決定の適用範囲を超える場合は、新たな決定イベントを出す（例: 小サンプルで決めた条件を
  全量データに適用する）。
- runs.jsonl の該当行に `"decisions": ["dec_001"]` で決定IDを紐付ける
- **Agentが新規に解析コード、設定ファイル、テンプレート等を作成する際**、研究者から明示的に指定されていない解析条件の決定は、既定値の設定を含め、すべて決定イベントの対象とする。選択根拠がない場合も、その旨を記録する（例: rationale に「根拠なし、X を採用した」）。
- 既定値通りで逸脱が無く、かつ従前の決定の適用範囲を超えていなければ決定イベントは不要（ノイズを増やさないため。ただし上記の通り、Agent が新規に作成した解析コード・設定ファイル・テンプレートへの既定値の設定は常に対象）。

数週間後「なんで lr 0.5 だったっけ」→ runs.jsonl の行 → 決定ID → 決定ログの rationale
を辿って答えられる。これが再開＋根拠説明の探索作業版。

## プロトコル A: 通常 run（単一マシン）

1. リポジトリに git 管理（コード＋データ）。実行時の `git rev-parse --short HEAD` を
   **code_sha** として記録（成果物とコードの版を縫う）
2. 解析条件を決定する前に L4 を開始する。決定記録トリガーに該当する選択がない場合に限り、
   決定ログは空でよい
3. 実行を**必ず証拠層で包む**（裸の stdout では外部証拠にならない）:
   - macOS: `script -r -q logs/run-001.log python code/analyze.py`
   - Linux: `sh {skill}/scripts/capture.sh logs/run-001.log python code/analyze.py`
     （timing・trailer は自動生成。罠は gotchas「証拠層（Linux）」参照）
   - Windows/pwsh: `pwsh -NoProfile -File {skill}/scripts/capture.ps1 -Log logs/run-001.log -Cmd python code/analyze.py`
     （コマンド名と引数は分けて渡す。パイプ等を使う場合は `-Cmd ./run-001.ps1` でスクリプトを指定）
   - 失敗した run のログも**消さない**（traceback が証拠になる——R2 で冷開始 Agent が
     自発的に発見して価値を実証した）
4. L2 追記（runs.jsonl に1行・JSON1行）:
   `{"run_id":"run-001","task":"...","data":"...","rows":N,"code_sha":"<short>","params":{...},"outputs":[...],"<成果指標>":...,"status":"ok","recorded_by":"<who> self-report","evidence":"logs/run-001.log (script -r)","decisions":[...]}`
5. コミット（成果物＋ログ＋自己申告）。message は `run-001: <説明>` 形式
6. L4 を閉鎖（contribution: direction=human, execution=ai）

## プロトコル B: 再開・監査（冷開始サブエージェント）

- 記憶ゼロのサブエージェントを起動し、**固定タスク文**（`references/audit-task.md`）＋
  リポジトリ経路**だけ**を渡す。タスク文に答え情報（期待値・改ざん箇所等）を入れると
  検出結果が無効になる——監査の独立性が命
- サブエージェントが 3者比較＋再導出（再実行）＋反事実を実行し `SUBAGENT_REPORT.md` を書く
- 改ざん検出テスト（嘘発見器）や別マシンへの発令時は、**発令書**で先に手順＋合格基準を固定し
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
  決定論的で、dry-run で予測可能。ただし改ざん信号が 10桁以上大きいことが前提
- git 層は hash が暗号的なので跨OS でそのまま検証可能（blob ID の再導出までできる）

## MCP の任意性（デグレード表）

| 部品 | 必須? | 無いとき |
|---|---|---|
| git / runs.jsonl / 証拠ログ | **必須** | 全部 plain file で成立 |
| TRACE MCP（ローカル stdio or ネットワークサーバ） | 任意 | `log_decision.py` → `decisions.jsonl`（同じフィールド名なので後で TRACE に移行可能） |
| eLabFTW MCP（機関Hub） | 任意 | git remote か zip 手渡し（発令書はファイルで） |
| サブエージェント実行環境 | 任意 | 人間が L1〜L4 を直接読む（監査の独立性は失われる） |

コア3層はファイルだけで動かし、MCP は拡張機能として扱う。

## 同梱スクリプト

- `scripts/capture.sh` — 証拠層（Linux。util-linux 2.23/2.37/2.39 で実測。ヘッダ/フッタの
  バージョン差を trailer で吸収し、start/end TS＋rc＋cmd を常に保証）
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
- `demo/README.md` — 最小再現デモ（嘘発見器）: setup.sh で4コミットの実験を構築し改ざんを
  2箇所仕込み、冷開始サブエージェントが検出・コミット特定する

## 境界

小規模・単独作業（データ数 MB 以下・操作者1名）の範囲。**GB級・複数人同時・外部査読**では
版管理の重層（DVC 等）と権限管理が再正当化される——このスキルはその下位レイヤーとして
動かし、重い層は別に足す。

## 変更履歴

- **1.7.0** (2026-12-28): PR #2（fix/windows-capture-and-evidence）の統合——capture.ps1 を
  書き直し: param() 廃止で残りの引数をそのままコマンドに渡し（子コマンドの -c や --log が
  吸収される回帰修正）・LASTEXITCODE を初期化し `exit $rc` で子プロセスの終了コードを返す
  （外部コマンドを呼ばない .ps1 にも rc=0）・stderr をログに残す・START 行にコマンド列を
  JSON argv で記録。verify_run.py を厳格化: C2 は END rc をログの最終行でのみ認める
  （コマンド出力の中の "END rc=0" で誤合格する穴を塞ぐ）・期待 stdout は出力行でのみ有効
  （START 行・trailer に含まれる分は数えない）・log_files 空は FAIL。C3 は run_id が文字列で
  1回ずつ出現することを要求し・追記行は JSON オブジェクトであること・evidence は C2 対象
  ログのいずれかを参照することを要求（Windows バックスラッシュパス・末尾注記・flattened
  配置に対応・絶対パスと .. は拒否）。tests/ に回帰テストを追加（verify_run 9件は Mac で
  合格・capture.ps1 4件は pwsh 無きためスキップ）。SKILL.md の Windows 実行例を引数分離形
  に更新。バージョンと変更履歴の追記（本行）は PR に伴っていなかったため別途記録。
- **1.6.0** (2026-12-28): PR #1（fix/capture-and-demo）の統合——capture.sh が引数分割を
  シェルクォートで保持（`sh -c 'exit 3'` が `sh -c exit 3`（rc=0）になるバグ修正、c3 で
  rc=3 伝播を実測）・-e 無環境ではログ中の [capture.sh child-rc N] 行から rc を読む
  （行が無ければ 1）。verify_run.py の C2 が証拠ログ2書式に対応（capture.ps1: 行頭TS＋
  END rc / capture.sh: 末尾 trailer。macOS の script -r は rc を残さないため対象外と明記）。
  デモは Linux 対応（capture.sh を自動選択）＋実験リポジトリをリポジトリ外に生成する
  盲検化（リポジトリ内への出力を拒否）。反事実 acc を実測値 0.905 に修正（旧 0.845 は
  noise 1.8 条件の誤った測定値だった）。監査人に SKILL.md を読ませない旨の注記を追加。
- **1.5.0** (2026-12-28): プロジェクト名を **SHIWORI（しをり）** に（frontmatter の識別子は
  `shiwori`）。正式名「Structured History of Investigations With Observations, Rationales
  and Iterations」とキャッチコピー・出典（西行『新古今和歌集』）・3役割（栞/枝折/しおり）を
  ヘッダに明記。description にブランド名を付加。
- **1.4.1** (2026-12-28): 日本語表記と記述の精密化（プロトコル語義は不変）——v1.3.0/v1.4.0 の
  新規テキストと demo/ に再発した「改ざn」（半角 n）13箇所を「改ざん」に統一（1.2.1 条項の
  旧表記は引用として保持）。L3 表「行頭TS＋rc が刻まれた実行transcript」を実ログ検証に基づき
  プラットフォーム別記述に改訂（macOS: 書き込み毎のバイナリTS・ログ内に rc なし。
  Linux/Windows: ヘッダ/フッタまたは trailer に TS＋rc）。capture.sh ヘッダ注釈の「2.32+」を
  実測バージョン範囲に修正（フッタ rc: 2.23 なし、2.37/2.39 にあり）。demo/audit-order.md の
  日付を実発令日に修正。
- **1.4.0** (2026-12-28): Linux 証拠層を追加——`scripts/capture.sh`（capture.ps1 の
  Linux 対応版）。util-linux 2.39.3 (Ubuntu 24.04 aarch64) / 2.37.2 (Ubuntu 22.04 x86_64) /
  2.23.2 (CentOS 7 バイナリ) で実測。罠発見: `-t FILE`（別引数）は FILE を typescript と
  誤認し timing が stderr 行く（2.37 実測）ため `--timing=FILE` の等号形式に統一。
  バージョン差（banner 形式・[COMMAND=]・フッタ rc の有無）を capture.sh の trailer
  （start/end TS＋rc＋cmd）で吸収。プロトコル A ステップ 3・5層表・gotchas に反映。
  跨OS 実測: デモ実験（analyze.py）macOS vs Linux(aarch64) で重みは byte 一致、
  bias は 1 ulp（rel 8.3e-17）のみ。
- **1.3.0** (2026-12-28): demo/ を追加——最小再現デモ（嘘発見器）。setup.sh が4コミットの
  実験リポジトリを決定論的に構築し改ざんを2箇所仕込む（内容は demo/ を参照）、
  audit-order.md が手順＋合格基準を事前固定。macOS で端到端検証済み: 冷開始サブエージェントが
  D1/D2 を検出・仕込みコミットを特定・再実行 byte 一致、さらに仕込み外の code_sha 曖昧さを
  発見（潜在D3 として発令書の期待結果に注記）。参照ファイルリストに demo/ を追加。
- **1.2.1** (2026-12-20): 日本語表記の修正のみ（プロトコル語義は不変）——「改ざn」を
  「改ざん」に統一（全ファイル）、「実行typescript」→「実行transcript」、「MCP は拡張子として
  扱う」→「拡張機能として扱う」、「下位互換として動かし」→「下位レイヤーとして動かし」、
  references 内の中国語混入「信息」→「情報」「每项」→「各項」、gotchas の「curl 直呼び」→
  「直呼出」「付け子」→「へのアクセス」「逃がす」→「フォールバックする」。
- **1.2.0** (2026-12-20): 決定記録トリガーに「既存条件を変更せずに使う場合でも、従前の決定の
  適用範囲（目的・データ・範囲・規模）を超えれば新たな決定イベントを出す」を追加し、「逸脱が
  無ければ不要」条項に適用範囲条件を付加。プロトコル A ステップ 2 を「解析条件を決定する前に
  L4 を開始し、トリガーに該当する選択がない場合に限り決定ログを空でよい」に修正（新規定との整合）。
  frontmatter の description に起動トリガーとして「解析手法の設計・解析コードや設定ファイルの
  新規作成」を追加（意思決定完了後にスキルが起動する問題の対策）。
- **1.1.0** (2026-12-20): 決定記録トリガーの拡張——Agent が新規に解析コード・設定ファイル・
  テンプレート等を作成する際、研究者から明示的に指定されていない解析条件の決定は既定値の
  設定を含めすべて決定イベントの対象とする（選択根拠が無くてもその旨を記録）。「既定値通りで
  逸脱が無ければ決定イベントは不要」の条項に上記との例外注記を追加。「resolve likewise」の
  英日混在表記を修正。
- **1.0.0**: 初版（5層モデル＋プロトコル A/B/C＋同梱スクリプト）。
