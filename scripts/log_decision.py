#!/usr/bin/env python3
"""research-record / log_decision.py — 決定ログのフォールバック（TRACE MCP が無いとき）.

REPO/decisions.jsonl に JSON 1行ずつ追記する。フィールド名は TRACE の決定イベントと
揃えてあるので、後で TRACE 環境に移行しても records は読める。

使い方:
  # 提案（テンプレ既定からの逸脱をした瞬間に呼ぶ）
  python3 log_decision.py REPO propose --what "lr を 0.5 -> 0.3 に" --why "収束が遅く 200 iters 不十分" --by ai

  # 解決（人間が判定: accepted / revised / rejected + note 推奨）
  python3 log_decision.py REPO resolve dec_001 --disposition accepted --note "同意" --by human

  # 一覧表示
  python3 log_decision.py REPO show

runs.jsonl の該当行に "decisions": ["dec_001"] を書いて紐付ける。
"""
import json, sys
from datetime import datetime, timezone
from pathlib import Path


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def load(repo: Path):
    p = repo / "decisions.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def append(repo: Path, rec):
    with open(repo / "decisions.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def next_id(records):
    n = max((int(r["id"].split("_")[1]) for r in records if r.get("id", "").startswith("dec_")),
            default=0) + 1
    return f"dec_{n:03d}"


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        sys.exit(2)
    repo, cmd = Path(sys.argv[1]), sys.argv[2]
    if not repo.exists():
        print(f"REPO が無い: {repo}"); sys.exit(2)
    rest = sys.argv[3:]
    records = load(repo)

    if cmd == "propose":
        kv = {}
        toks = rest[:]
        i = 0
        while i < len(toks):
            t = toks[i]
            if t.startswith("--"):
                key = t[2:]
                val = toks[i + 1] if i + 1 < len(toks) and not toks[i + 1].startswith("--") else "true"
                kv[key] = val
                i += 2
            else:
                i += 1
        if "what" not in kv:
            print("--what 必須"); sys.exit(2)
        rec = {
            "id": next_id(records),
            "ts": now_iso(),
            "type": "decision",
            "description": kv["what"],
            "rationale": kv.get("why", ""),
            "proposed_by": kv.get("by", "ai"),
            "disposition": "proposed",
        }
        append(repo, rec)
        print(f"{rec['id']} proposed: {rec['description']}")
        print(f'  runs.jsonl に "decisions": ["{rec["id"]}"] を紐付けてください')

    elif cmd == "resolve":
        if len(rest) < 2:
            print("使い方: resolve dec_NNN --disposition accepted [--note ...] [--by human]"); sys.exit(2)
        dec_id = rest[0]
        kv = {}
        toks = rest[1:]
        i = 0
        while i < len(toks):
            t = toks[i]
            if t.startswith("--"):
                key = t[2:]
                val = toks[i + 1] if i + 1 < len(toks) and not toks[i + 1].startswith("--") else "true"
                kv[key] = val
                i += 2
            else:
                i += 1
        if not any(r.get("id") == dec_id for r in records):
            print(f"{dec_id} が見つからない"); sys.exit(2)
        disposition = kv.get("disposition", "")
        if disposition not in ("accepted", "revised", "rejected"):
            print("--disposition は accepted / revised / rejected"); sys.exit(2)
        rec = {
            "id": dec_id,
            "ts": now_iso(),
            "type": "decision_resolution",
            "disposition": disposition,
            "resolved_by": kv.get("by", "human"),
            "note": kv.get("note", ""),
        }
        append(repo, rec)
        print(f"{dec_id} {disposition} by {rec['resolved_by']}")

    elif cmd == "show":
        for r in records:
            line = f"{r.get('id','?')} [{r.get('type')}] {r.get('description','')}"
            if r.get("disposition"):
                line += f" -> {r['disposition']}"
            if r.get("note"):
                line += f" ({r['note']})"
            print(f"  {r.get('ts','')} {line}")
        if not records:
            print("  (なし)")

    else:
        print(__doc__)
        sys.exit(2)


if __name__ == "__main__":
    main()
