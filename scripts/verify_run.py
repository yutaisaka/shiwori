#!/usr/bin/env python3
"""research-record / verify_run.py — 合格検証（baseline vs candidate + spec JSON）.

research-record の「3者比較」を自動判定する。R-W1 の verify_r-w1.py を汎用化したもの。

使い方:
  python3 verify_run.py --baseline DIR --candidate DIR --spec SPEC.json

spec JSON の形式（例は R-W1 のもの）:
{
  "expected_stdout": "run-001 ok: accuracy=0.7150 top=acc_y",
  "baseline_commits": ["bcfe2bb", "5fb3f9b", "009121c"],
  "new_commits_max": 1,
  "rel_tol": 1e-15,
  "exact_fields": ["accuracy", "iters", "lr", "feats"],
  "model_files": ["model.json"],
  "svg_files": [{"baseline": "figs/feature_importance.svg", "candidate": "feature_importance.svg"}],
  "runs_file": "runs.jsonl",
  "log_files": ["logs/run-win-001.log"],
  "git_evidence": "git-evidence-win.txt",
  "trace_glob": "trace_*.json",
  "new_run_ids": ["run-win-001"],
  "report_checks": {"run-win-001": {"accuracy": 0.715, "params.lr": 0.5}}
}

ファイル項は文字列（baseline と candidate で同一パス）または
{"baseline": ..., "candidate": ...}（flattened 証拠ディレクトリなどで
パスが異なる場合）のどちらでもよい。

判定:
  C1 git        git-evidence 内で baseline コミットが全件在り・新コミットが上限以内
  C2 外部証拠   各ログ: 期待 stdout・TS・rc=0。書式は2種に対応:
                capture.ps1（行頭TS＋END rc=N）/ capture.sh（末尾の trailer 行）。
                macOS の script -r は rc を残さないため対象外
  C3 自己申告   baseline 行 byte不変（CRLF正規化後）・追記行数=new_run_ids 数・
                各 run_id が1回ずつ出現・evidence が C2 対象ログを参照・report_checks
  C4 値         model_files: 数値葉の rel diff < rel_tol・exact_fields は完全一致
  C5 byte差     svg: CRLF正規化後 byte一致 / model: 同上、または 1ulp 値の置換で
                baseline と一致（= byte差が CRLF＋数値桁で説明可能）
  C6 TRACE      trace_*.json が ended
  C7 完全性     必須ファイルの欠落なし
出力: 各候補ファイルの sha256 表（Hub の記録値との突合用）＋ PASS/FAIL 一覧。
exit 0 = 全PASS。
"""
import argparse, hashlib, json, re, sys
from pathlib import Path, PureWindowsPath


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def norm_crlf(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def rel_diff(a: float, b: float) -> float:
    return abs(a - b) / max(1.0, abs(a), abs(b))


def num_leaves(obj, path=""):
    """JSON の数値葉を (パス, 値) 列で返す（bool は除外）。パスは "weights[0]" 形式。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from num_leaves(v, f"{path}.{k}" if path else k)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from num_leaves(v, f"{path}[{i}]")
    elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
        yield path, obj


def get_path(obj, dotted):
    """"weights[0]" / "accuracy" 形式のパスで JSON を辿る。"""
    cur = obj
    if dotted == "":
        return cur
    for name, idx in re.findall(r"([^.\[\]]+)|\[(\d+)\]", dotted):
        cur = cur[name] if name else cur[int(idx)]
    return cur


def pair_path(e, B: Path, C: Path):
    """spec のファイル項: 文字列(両側同一パス) or {baseline:..., candidate:...}.
    後者は flattened 証拠ディレクトリ（例: win-evidence/ に平置き）に対応。"""
    if isinstance(e, dict):
        b = B / e["baseline"] if "baseline" in e else C / e["candidate"]
        c = C / e["candidate"] if "candidate" in e else B / e["baseline"]
        return b, c
    return B / e, C / e


def references_log(evidence, root, logs):
    """追記行の evidence は候補側の log_files のいずれかを指すこと。"""
    if not isinstance(evidence, str) or not evidence.strip():
        return False
    # 空白を含むパスと末尾の注記（例: " (capture.ps1)"）を区別する。
    # Windows 由来の区切り文字も他の OS で扱えるようにする。
    ref = PureWindowsPath(re.sub(r"\s+\([^()]*\)$", "", evidence.strip()))
    if ref.anchor or ".." in ref.parts or not ref.name:
        return False
    path = root.joinpath(*ref.parts)
    if path in logs:
        return True
    # 平置きで手渡された場合だけ、候補直下の検証対象ログに対応させる。
    return (root / ref.name) in logs and not path.exists()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--spec", required=True)
    args = ap.parse_args()
    B = Path(args.baseline)
    C = Path(args.candidate)
    S = json.loads(Path(args.spec).read_text())

    results = []

    def record(n, name, ok, detail):
        results.append((n, name, bool(ok), detail))
        print(f"[{'PASS' if ok else 'FAIL'}] C{n} {name}: {detail}")

    # ---------- 入力チェック ----------
    model_pairs = [pair_path(f, B, C) for f in S.get("model_files", [])]
    svg_pairs = [pair_path(f, B, C) for f in S.get("svg_files", [])]
    log_pairs = [pair_path(f, B, C) for f in S["log_files"]]
    missing = []
    for _b, c in model_pairs + svg_pairs + log_pairs:
        if not c.is_file():
            missing.append(f"candidate:{c.name}")
    if not (B / S["runs_file"]).exists():
        missing.append(f"baseline:{S['runs_file']}")
    if not (C / S["runs_file"]).exists():
        missing.append(f"candidate:{S['runs_file']}")
    if missing:
        print(f"欠落ファイル: {missing}")
        sys.exit(2)

    print(f"== candidate({C}) の sha256（Hub 記録値との突合用）==")
    for p in sorted(C.rglob("*")):
        if p.is_file():
            print(f"  {p.relative_to(C)}: {sha256(p)}  ({p.stat().st_size} B)")

    # ---------- C1: git ----------
    ge = C / S["git_evidence"] if S.get("git_evidence") else None
    if ge and ge.exists():
        txt = ge.read_text(encoding="utf-8", errors="replace")
        ok_base = all(c in txt for c in S["baseline_commits"])
        new = [l for l in txt.splitlines()
               if re.match(r"^[0-9a-f]{7,40} ", l)
               and not any(c in l for c in S["baseline_commits"])]
        shorts = [l.split()[0] for l in new]
        head = re.search(r"^([0-9a-f]{32,40})\s*$", txt, re.M)
        head_ok = (not head) or any(head.group(1).startswith(s) or s.startswith(head.group(1)[:7])
                                     for s in shorts)
        max_new = S.get("new_commits_max", 1)
        record(1, "git", ok_base and len(shorts) <= max_new and head_ok,
               f"baseline{len(S['baseline_commits'])}件在り / 新commit {len(shorts)}件(上限{max_new}): {shorts} / HEAD突合={'是' if head_ok else '否'}")
    else:
        record(1, "git", False, "git-evidence 欠落（手動確認: git log --oneline / rev-parse HEAD）")

    # ---------- C2: 外部証拠 ----------
    if not log_pairs:
        record(2, "外部証拠", False, "log_files が空")
    ps_ts = re.compile(r"^\[\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [^\]]+\] ")
    for _lf, lc in log_pairs:
        lines = lc.read_text(encoding="utf-8", errors="replace").rstrip().splitlines()
        # rc は両書式とも最終行で判定。コマンド自体に期待文字列が含まれても出力とは数えない。
        last = lines[-1] if lines else ""
        trailer = re.match(r"^\[capture\.sh\] start=\S+Z end=\S+Z rc=(\d+) ", last)
        if trailer:
            has_ts, ts_detail = True, "trailer TS=有"
            has_rc0 = trailer.group(1) == "0"
            output = lines[:-1]
            if output and (output[0].startswith("Script started ") or "[COMMAND=" in output[0]):
                output = output[1:]
            if output and (output[-1].startswith("Script done ") or "[COMMAND_EXIT_CODE=" in output[-1]):
                output = output[:-1]
        else:
            ts = [ps_ts.sub("", line) for line in lines if ps_ts.match(line)]
            has_ts = len(ts) >= 3 and ts[0].startswith("START: ")
            ts_detail = f"行頭TS={len(ts)}行"
            has_rc0 = bool(ps_ts.match(last)) and ts[-1] == "END rc=0"
            output = ts[1:-1]
        has_stdout = any(S["expected_stdout"] in line for line in output)
        record(2, f"外部証拠:{lc.name}", has_stdout and has_rc0 and has_ts,
               f"stdout行={'有' if has_stdout else '欠'} / {ts_detail} / rc=0={'有' if has_rc0 else '欠'}")

    # ---------- C3: 自己申告 ----------
    mac_lines = [l for l in (B / S["runs_file"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    win_lines = [l for l in (C / S["runs_file"]).read_text(encoding="utf-8").splitlines() if l.strip()]
    ok_prefix = all(norm_crlf(a.encode()) == norm_crlf(b.encode())
                    for a, b in zip(mac_lines, win_lines[:len(mac_lines)]))
    n_new = len(win_lines) - len(mac_lines)
    ok_count = n_new == len(S["new_run_ids"])
    detail3 = [f"baseline行不変={'是' if ok_prefix else '否'}", f"追記{n_new}行(期待{len(S['new_run_ids'])})"]
    ok_all = ok_prefix and ok_count
    logs = {lc for _, lc in log_pairs}
    seen = set()
    for line in win_lines[len(mac_lines):]:
        try:
            sr = json.loads(line)
        except Exception as e:
            ok_all = False
            detail3.append(f"JSONパース失敗: {e}")
            continue
        if not isinstance(sr, dict):
            ok_all = False
            detail3.append("追記行が JSON オブジェクトではない")
            continue
        rid = sr.get("run_id")
        if not isinstance(rid, str) or rid not in S["new_run_ids"] or rid in seen:
            ok_all = False
            detail3.append(f"run_id={rid!r} が未指定または重複")
            continue
        seen.add(rid)
        ev = sr.get("evidence")
        if not references_log(ev, C, logs):
            ok_all = False
            detail3.append(f"{rid}.evidence が欠落または検証対象ログと不一致: {ev!r}")
        for dotted, want in (S.get("report_checks", {}).get(rid, {})).items():
            try:
                got = get_path(sr, dotted)
            except Exception:
                got = None
            if got != want:
                ok_all = False
                detail3.append(f"{rid}.{dotted}: 期待 {want!r} 実際 {got!r}")
    record(3, "自己申告⇔証拠", ok_all, " / ".join(detail3))

    # ---------- C4: 値（rel_tol 内＋exact_fields） ----------
    c4_ok, c4_detail = True, []
    for bf, cf in model_pairs:
        a = json.loads(bf.read_text(encoding="utf-8"))
        b = json.loads(cf.read_text(encoding="utf-8"))
        la, lb = dict(num_leaves(a)), dict(num_leaves(b))
        max_rel = max((rel_diff(x, y) for x, y in zip(la.values(), lb.values()) if x != y),
                      default=0.0)
        tol = S.get("rel_tol", 1e-15)
        if max_rel >= tol:
            c4_ok = False
            c4_detail.append(f"{cf.name}: max_rel={max_rel:.2e} >= tol {tol:g}")
        for field in S.get("exact_fields", []):
            if get_path(a, field) != get_path(b, field):
                c4_ok = False
                c4_detail.append(f"{cf.name}.{field}: {get_path(a, field)!r} != {get_path(b, field)!r}")
    record(4, "値", c4_ok, "OK (max_rel < tol, exact_fields 一致)" if c4_ok else "; ".join(c4_detail))

    # ---------- C5: byte差（CRLF＋1ulp 説明） ----------
    c5_ok, c5_detail = True, []
    for bf, cf in svg_pairs:
        ident = norm_crlf(bf.read_bytes()) == norm_crlf(cf.read_bytes())
        c5_ok = c5_ok and ident
        c5_detail.append(f"{cf.name}: CRLF正規化後byte一致={'是' if ident else '否'}")
    for bf, cf in model_pairs:
        a_bytes = norm_crlf(bf.read_bytes())
        c_bytes = norm_crlf(cf.read_bytes())
        if a_bytes == c_bytes:
            c5_detail.append(f"{cf.name}: byte一致")
            continue
        a = json.loads(a_bytes)
        b = json.loads(c_bytes)
        s = c_bytes
        for path, av in num_leaves(a):
            try:
                bv = get_path(b, path)
            except Exception:
                continue
            if av != bv and isinstance(av, (int, float)) and isinstance(bv, (int, float)):
                s = s.replace(repr(bv).encode(), repr(av).encode())
        expl = (s == a_bytes)
        c5_ok = c5_ok and expl
        c5_detail.append(f"{cf.name}: CRLF+数値差で説明可能={'是' if expl else '否'}")
    record(5, "byte差", c5_ok, " / ".join(c5_detail))

    # ---------- C6: TRACE ----------
    glob = S.get("trace_glob", "trace_*.json")
    traces = list(C.glob(glob))
    if traces:
        try:
            t = json.loads(traces[0].read_text(encoding="utf-8"))
            ok6 = t.get("ended") is not None and t.get("status") in ("completed", "ended")
            record(6, "TRACE", ok6, f"{t.get('id')}: ended={t.get('ended')} status={t.get('status')} events={len(t.get('events', []))}")
        except Exception as e:
            record(6, "TRACE", False, f"パース失敗: {e}")
    else:
        record(6, "TRACE", False, f"{glob} 欠落")

    # ---------- C7: 完全性 ----------
    record(7, "完全性", not missing,
           "全必須ファイル到達（sha256 は上表で Hub 記録値と突合）" if not missing else f"欠落: {missing}")

    # ---------- サマリ ----------
    n_pass = sum(1 for _, _, ok, _ in results if ok)
    n_total = len(results)
    print(f"\n== サマリ: {n_pass}/{n_total} PASS ==")
    if n_pass < n_total:
        print("FAIL項目:", [f"C{n} {name}" for n, name, ok, _ in results if not ok])
    sys.exit(0 if n_pass == n_total else 1)


if __name__ == "__main__":
    main()
