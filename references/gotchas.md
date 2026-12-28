# Gotcha シート（research-record・実測済み）

新しい OS / 環境 / インスタンスでこのプロトコルを回す前に読む。
全部「1回ハマって分かった」もの。発令書にも転記する。

## eLabFTW（機関Hub）

- **HTTP/2 で `Authorization` が時折 401** → curl 直呼出なら `--http1.1` ＋ 401 のとき
  同一操作を1回リトライが必須。MCP 経由でも 401 が来たら1回リトライ
  （同一 key・同一操作の2回目は通る）
- **5.x には blocks API が無い**——step の内容は `body`（markdown）に入る。
  `title` だけで作ると空 step になる（2.x の blocks 概念は廃止）
- ファイル添付は `POST /experiments/{id}/uploads`（multipart）。
  **本体のダウンロードは `GET /experiments/{id}/uploads/{uploadId}?format=binary`**
  （`/file` や `/uploadfile` へのアクセスはメタJSONを返すだけ）
- eLabFTW 側が **sha256 を自動記録**（メタAPI で読める）——アップロード後は
  「ローカル sha256 = eLabFTW 記録値」の突合で完全性を確認する
- tags は `{"tags":[...]}` 配列形式（単数 `tag` は 400）
- 添付を2回 POST すると重複が残る——成功判定を曖昧にすると重複アップロードになる
  （`list attachments` で確認して `DELETE` で片付ける）

## 証拠層

- macOS `script`: 記録は `script -r -q <log> <cmd>`。**`-T` は再生モード専用**
  （記録モードに `-c` は無い——コマンドは直接引数）。再生:
  `script -p -q -T '%n@ %s [%Y-%m-%d %T]%n' <log>`
- Windows `capture.ps1`: **このスキルに同梱のファイル版を使う**。初期版は行頭の
  `"[(Ts)]"` が補間されずリテラルになるバグがあった（= タイムスタンプが刻まれない）
- 代替候補 `Start-Transcript`: セッションヘッダの時刻のみで**行単位のタイムスタンプが
  無い**＝弱い。証拠としては採用しない
## 証拠層（Linux: util-linux / coreutils script）

- **`scripts/capture.sh` を使う**（capture.ps1 の Linux 対応版）。裸の `script` で
  `-t FILE`（別引数）を使うと**罠**: util-linux は FILE を typescript ファイルと誤認し、
  timing が stderr に行く（2.37 実測: typescript が `m1.timing` に入った）。
  タイミングは必ず `--timing=FILE` の**等号形式**で
- banner/フッタは**バージョンで形式が変わる**（実測表）:
  | util-linux | banner | [COMMAND=] | フッタ rc | -e |
  |---|---|---|---|---|
  | 2.23.2 (el7) | 旧形式（ctime） | なし | なし | ○ |
  | 2.37.2 (22.04) | ISO TS | なし | ○ | ○ |
  | 2.39.3 (24.04) | ISO TS | ○ | ○ | ○ |
  → バージョン非依存の start/end TS＋rc＋cmd は **capture.sh の trailer 行**が保証する。
  監査時は banner 形式を見ずに trailer と内容部で判定する
- `-e, --return`（子プロセス rc 返却）は 2.23 で実測確認（2.27+ だと思っていたが
  2.23.2 にある）。coreutils < 8.25 は無い想定 → capture.sh が rc をログに埋め込む
- 内容部は pty 経由で**行末 CRLF**、banner/trailer は LF——byte 比較時は `\r` を除去
- coreutils の `script`（coreutils パッケージ版）は未実測。distros はほぼ util-linux
  （Ubuntu 24.04 は bsdutils 提供）——`script --help` で `--return`/`--timing` を確認してから使う
- 旧一行レシピ `script -a -q -t <timing> <log> /bin/sh -c "<cmd>"` は**無効**（util-linux は
  位置引数のコマンド引数を持たない）。2026-12-28 に実測で置換

## git（跨OS）

- `autocrlf=true`（Windows デフォルト）: 作業ツリーは CRLF、**コミット時は LF に正規化**
  → コミットレベルでは OS 差が消える（blob が byte 同一になりうる）
- 検証は**作業ツリー**（CRLF のまま）と**コミット blob**（LF 正規化後）の2段でやる
- **blob ID（`git hash-object`）は 40桁hex = SHA-1**。ファイル sha256（64桁）と
  混同しない——証拠ファイルに書くときは「blob id」とラベルする
- zip 経由のリポジトリ移動: zip は `.git` を含める（履歴が命）。展開先で
  `git log` / `rev-parse HEAD` を必須チェック値と照合する

## 数値（跨OS 比較）

- macOS libm vs Windows ucrt: `math.exp` と `**`（pow）で**末尾1桁（1 ulp）**が
  ずれうる（rel 1e-16 程度）。**決定論的**——dry-run で予測可能、本番と一致する
- 比較は byte 一致でなく **value-level（rel < 1e-15）＋ byte差の説明**（CRLF＋1ulp桁
  だけなら説明可能）の2段にする
- 表示桁 `.3f` 程度の図表には 1 ulp が不可視（byte差ゼロになりうる）——
  「図表が完全一致」は意外ではない

## TRACE（決定ログ）

- `participants` には `id` 必須（name だけではエラー）
- **AI が自分の propose を resolve すると `spec §3.6` 警告**（構造的には人間 resolve が
  望ましい。警告だけで止まる）
- contribution に `conversation_snippet` を入れると `spec §3.4.1` 警告が消える
- `related_decision_ids` は**同一セッション内の** event id しか参照できない
  （別セッションの evt を参照すると Dangling reference でエラー）
- MCP サーバー未設定なら `scripts/log_decision.py`（decisions.jsonl フォールバック）に
  フォールバックする。フィールド名は揃えてあるので後で TRACE に移行可能

## サブエージェント（冷開始）

- **fork/summary で親会話のコンテキストを渡すと冷開始が壊れる**——独立起動し、
  固定タスク文＋パスだけ渡す
- 再実行で tracked ファイルを上書きされないよう「修正コピーで実行せよ」と
  タスク文に明記する（上書きされたら `git restore` で戻す——戻す前に上書き内容を
  記録しておくと証拠が増える）
