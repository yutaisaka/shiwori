# SHIWORI（しをり）

**Structured History of Investigations With Observations, Rationales and Iterations**

> 〜まだ見ぬ花を、尋ねるために。〜
>
> *吉野山 去年（こぞ）のしをりの 道かへて まだ見ぬかたの 花を尋ねむ*
> — 西行法師（『新古今和歌集』）

Agent が実験・解析を行う時代のための、**Agent ネイティブな研究記録プロトコル**。
git ＋ 3つのログ（自己申告・外部証拠・決定）＋ 記憶ゼロのサブエージェント監査で、
「なぜその条件か」「これは本物か」「途中で離陸しても戻れるか」を、数週間後も答えられるようにする。
DVC / MLflow / Quarto は不要（小規模・単独作業の範囲）。

## なぜこの名前か

「しをり」は三重の意味を持ち、このプロトコルの三つの役割がそのままになっています:

```mermaid
flowchart LR
    S["**SHIWORI**<br/>（しをり）"]
    S --> B1["栞<br/>（本の栞）<br/>記録の現在位置<br/>runs.jsonl ＋ git"]
    S --> B2["枝折<br/>（道しるべの枝折）<br/>辿った道の痕<br/>証拠ログ ＋ git 履歴"]
    S --> B3["しおり<br/>（ガイドのしおり）<br/>戻ってくるための案内<br/>冷開始再開・監査"]
```

出典の歌は「去年つけた栞の道に戻り、まだ見ぬ花を尋ねにゆく」——
**記録（栞）でかつての条件の道に戻り、そこからの続き（まだ見ぬ花）を求めに行く**、
というのがこのプロトコルがやろうとしていることです。

## 何をするものか

### 解決する問題

Agent が研究を記録する場合、記録は「Agent の自己申告」に依存し、申告は**嘘をついたり忘れたりする**
（`demo/` では実際に改ざんを仕込んで検出させています）。対策は真の単一ソースを**持たない**こと——
3つの独立した情報源を作り、常に照合する:

```mermaid
flowchart LR
    A["① 自己申告<br/>runs.jsonl (L2)<br/>——最弱（改ざん可能・実証済み）"]
    B["② 外部証拠<br/>logs/ (L3)<br/>TS＋rc が刻まれた transcript"]
    C["③ 再導出（再実行）<br/>code/ (L1)<br/>——最強（コードから再現）"]
    A & B & C --> J{"3者比較<br/>（冷開始サブエージェント）"}
    J -->|整合| OK["記録は整合<br/>→ 再開していい"]
    J -->|不一致 D1..Dn| BAD["改ざん信号<br/>コミット特定 ＋ 反事実再実行"]
```

- **信頼順位** `自己申告 < 外部証拠 < 再導出` は設計上の仮説ではなく、
  記憶ゼロの Agent が申告なしで自力に導出した実測値（デモ R3）
- **桁差の設計**: 改ざん信号（lr 変更で重み ~1e-2 変化）は跨 OS の浮動小数点ノイズ
  （1 ulp, rel ~1e-16）より **10桁以上大きい** → 「1 ulp までノイズ、それ以上は嘘」が判定基準になる
- **L4 決定ログ**が「なぜその条件か」（rationale）を記録する——Agent が新規にコード・設定・
  テンプレートを作る際の既定値決定も、適用範囲を超えて使い回す場合も、決定イベントの対象

### 5層モデル（＋任意の機関層）

```mermaid
flowchart TB
    subgraph CORE["コア（ファイルだけで成立）"]
        L1["**L1 版管理** — git<br/>コード・データ・成果物の hash 識別（code_sha）"]
        L2["**L2 自己申告** — runs.jsonl<br/>1 run = 1 行。条件・成果・証拠の指し"]
        L3["**L3 外部証拠** — 証拠層<br/>macOS: script -r / Linux: capture.sh / Windows: capture.ps1"]
    end
    subgraph VERIFY["判定と監査"]
        L4["**L4 決定ログ** — TRACE MCP / decisions.jsonl<br/>なぜその条件か（提案/受理の rationale）"]
        L5["**L5 再開・監査** — 冷開始サブエージェント<br/>記憶ゼロで 3者比較 ＋ 再実行 ＋ コミット特定"]
    end
    L0["**L0 機関Hub**（任意）— eLabFTW 等<br/>sha256 の機関側固定・別マシン間の非同期手渡し"]
    L0 -. "アップロード / 検証" .-> L1
    L2 -. "decisions[]" .-> L4
    L3 -. "code_sha で版を縫う" .-> L1
    L5 -. "照合" .-> L2
    L5 -. "照合" .-> L3
    L5 -. "再導出" .-> L1
    style L2 fill:#ffe3e3
    style L4 fill:#fff3cd
```

| 層 | 担保できないこと（正直な表） |
|---|---|
| L1 git | 未コミットの作業ツリー変更。改ざんのコミット**特定**はできるが意図までは証明しない |
| L2 runs.jsonl | **自己申告なので改ざんされる**（実証済み） |
| L3 証拠ログ | ファイル自体は改ざん可能（tamper-evident ではない） |
| L4 決定ログ | ここも自己申告制。作法の強制が唯一の保障 |
| L5 冷開始監査 | LLM の限界。監査コスト = 毎回フル再調査 |

### run と監査の流れ

```mermaid
sequenceDiagram
    participant H as 人間（研究者）
    participant A as Agent
    participant D as L4 決定ログ
    participant E as L3 証拠層
    participant R as L1/L2 git ＋ runs.jsonl

    H->>A: 解析の設計（条件の決定）
    A->>D: 逸脱・新規既定値・適用範囲超過 → propose
    H-->>A: resolve（accepted / revised / rejected）
    A->>E: 実行を証拠層で包む（必ず）
    E-->>R: TS＋rc の transcript
    A->>R: runs.jsonl 追記（自己申告）＋ コミット
    Note over H,R: —— 数週間後・別マシン・別OS ——
    H->>A2: 冷開始サブエージェント起動（固定タスク文＋パス**だけ**）
    A2->>R: 記録を読む
    A2->>E: 再実行（再導出）
    A2-->>H: SUBAGENT_REPORT.md（D1..Dn ＋ コミット特定 ＋ 信頼度）
```

答え情報をタスク文に入れると検出結果が「答え合わせ」になって無効になる——
**監査の独立性が命**です。

## 今すぐ試す（10分）

```
git clone git@github.com:yutaisaka/shiwori.git
cd shiwori
bash demo/setup.sh        # 4コミットの実験を構築し、改ざんを2箇所仕込む
```

その後は `demo/README.md` の手順 2（冷開始監査）を自分の Agent で実行し、
`demo/audit-order.md` の合格基準に照合してください。期待される結果（判定側のみ）も発令書に書いてあります。

## リポジトリ構成

このリポジトリは **Agent Skill としてそのまま使えます**（ルートに `SKILL.md`）。
自分の Agent の Skills ディレクトリにコピー/clone するだけで起動トリガー（description）が働きます。

| パス | 内容 |
|---|---|
| `SKILL.md` | プロトコル本体（5層モデル・決定記録トリガー・プロトコル A/B/C・境界・変更履歴） |
| `references/architecture.md` | 5層の詳細・信頼順位の実測・境界（DVC 等への卒業ライン） |
| `references/audit-task.md` | 冷開始サブエージェントの固定タスク文2種（監査版・再開版） |
| `references/order-template.md` | 発令書テンプレ（手順＋合格基準を事前固定） |
| `references/gotchas.md` | 実測済み gotcha シート（macOS/Linux/Windows・git・数値・MCP） |
| `scripts/capture.sh` | 証拠層（Linux。util-linux 2.23/2.37/2.39 で実測） |
| `scripts/capture.ps1` | 証拠層（Windows/pwsh） |
| `scripts/log_decision.py` | 決定ログのフォールバック（TRACE MCP が無いとき） |
| `scripts/verify_run.py` | 合格検証（baseline vs candidate ＋ spec JSON で自動判定） |
| `demo/` | 最小再現デモ（嘘発見器）: setup.sh ＋ 発令書 ＋ README |

## 境界（いつこの構成でなくなるか）

- **成立範囲**: データ 数 MB 以下・操作者 1名・検証は別 OS の1台（= 本デモの範囲）
- **卒業ライン**: GB級 → DVC 等を L1 に追加 / 複数人同時 → 権限・ロック機構 /
  外部の査読・監査 → tamper-evident な証拠層。どの規模でも **L4 決定レイヤーは必要**
  （DVC/MLflow の管轄外）——SKILL.md「境界」節を参照

## License

[MIT](LICENSE) — Copyright (c) 2026 Yuta Isaka
