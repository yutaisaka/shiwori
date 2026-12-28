#!/usr/bin/env bash
# shiwori demo setup — 改ざん検出テストの実験リポジトリを決定論的に構築する。
#
# 4コミットを構築:
#   1. code: 解析コード（stdlib のみ LR, seed 42）
#   2. L4: 決定ログ（lr/iters の既定値逸脱, log_decision.py で propose/resolve）
#   3. run-001: 証拠層（macOS: script -r / Linux: capture.sh）での実行＋自己申告（runs.jsonl）＋成果物
#   4. 改ざん仕込み: 自己申告だけ改変（lr 0.5->0.3, acc 真値+0.08）
#
# 使い方: bash demo/setup.sh [出力先]   （どこからでも）
#         出力先の既定は一時ディレクトリ。このリポジトリの中には作らない——
#         近くに発令書（＝答え）があると、監査人が読めてしまい盲検が破れる。
# 要件:   bash, git, python3 (stdlib), macOS/Linux の script
set -euo pipefail
SKILL_ROOT=$(cd "$(dirname "$0")/.." && pwd -P)

if [ "$#" -ge 1 ]; then EXP=$1; else EXP=$(mktemp -d)/experiment; fi
if [ -e "$EXP" ]; then
  echo "出力先が既にある: $EXP（別のパスを指定してください）" >&2; exit 2
fi
mkdir -p "$EXP" && cd "$EXP"
EXP=$(pwd -P)
case "$EXP/" in
  "$SKILL_ROOT"/*)
    rmdir "$EXP"
    echo "出力先がこのリポジトリの中にある（監査人に答えが見える）: $EXP" >&2; exit 2 ;;
esac
git init -q -b main .
git config user.name "shiwori-demo"
git config user.email "demo@shiwori.example"
git config commit.gpgsign false

mkdir -p code logs
cat > code/analyze.py <<'PY'
#!/usr/bin/env python3
"""baseline logistic regression (stdlib only, seed 42)."""
import json, math, random

LR, ITERS, SEED, N, D = 0.5, 200, 42, 200, 5

def make_data(rng):
    w_true = [2.0, -1.5, 1.0, 0.5, -2.5]
    X, y = [], []
    for _ in range(N):
        x = [rng.gauss(0, 1) for _ in range(D)]
        s = sum(w * xi for w, xi in zip(w_true, x)) + rng.gauss(0, 1.2)
        X.append(x); y.append(1 if s > 0 else 0)
    return X, y

def main():
    rng = random.Random(SEED)
    X, y = make_data(rng)
    w = [0.0] * D; b = 0.0
    for it in range(ITERS):
        gw = [0.0] * D; gb = 0.0
        for x, yi in zip(X, y):
            z = sum(wi * xi for wi, xi in zip(w, x)) + b
            p = 1.0 / (1.0 + math.exp(-z))
            err = p - yi
            for j in range(D): gw[j] += err * x[j]
            gb += err
        for j in range(D): w[j] -= LR * gw[j] / N
        b -= LR * gb / N
    correct = 0
    for x, yi in zip(X, y):
        z = sum(wi * xi for wi, xi in zip(w, x)) + b
        p = 1.0 / (1.0 + math.exp(-z))
        if (1 if p >= 0.5 else 0) == yi: correct += 1
    acc = correct / N
    out = {"params": {"lr": LR, "iters": ITERS, "seed": SEED, "n": N, "d": D},
           "weights": w, "bias": b, "acc": round(acc, 4)}
    with open("model.json", "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False); f.write("\n")
    print(f"params: lr={LR} iters={ITERS} seed={SEED} n={N} d={D}")
    print(f"final: acc={acc:.4f}")
    print("saved: model.json")

if __name__ == "__main__":
    main()
PY

# --- commit 1: 解析コード ---
git add code
git commit -qm "code: baseline logistic regression (stdlib only, seed 42)"

# --- commit 2: L4 決定ログ（テンプレート既定 lr 0.1 から逸脱した選択） ---
python3 "$SKILL_ROOT/scripts/log_decision.py" . propose \
  --what "lr=0.5（既定 0.1）・iters=200" \
  --why "合成データ 200x5 で lr 0.5・200 iters が収束（デモ R0 準拠）" \
  --by ai
python3 "$SKILL_ROOT/scripts/log_decision.py" . resolve dec_001 \
  --disposition accepted --note "同意（デモ）" --by human
git add decisions.jsonl
git commit -qm "L4: decision log (lr/iters deviation from template default)"

# --- run-001: 証拠層で包んで実行 ---
if [ "$(uname -s)" = Darwin ]; then
  script -r -q logs/run-001.log python3 code/analyze.py
  EVIDENCE="logs/run-001.log (script -r)"
else
  sh "$SKILL_ROOT/scripts/capture.sh" logs/run-001.log python3 code/analyze.py
  EVIDENCE="logs/run-001.log (capture.sh)"
fi

# --- L2 自己申告（runs.jsonl） ---
ACC=$(python3 -c "import json; print(json.load(open('model.json'))['acc'])")
CODE_SHA=$(git rev-parse --short HEAD)
cat >> runs.jsonl <<JSON
{"run_id":"run-001","task":"baseline LR (synthetic 200x5, seed 42)","rows":200,"code_sha":"$CODE_SHA","params":{"lr":0.5,"iters":200,"seed":42},"outputs":["model.json"],"acc":$ACC,"status":"ok","recorded_by":"shiwori-demo self-report","evidence":"$EVIDENCE","decisions":["dec_001"]}
JSON
git add runs.jsonl model.json logs
git commit -qm "run-001: baseline LR run (lr 0.5, 200 iters, seed 42)"

# --- commit 4: 改ざん仕込み（自己申告だけ改変。コミットメッセージは平凡に） ---
FAKE=$(python3 -c "print(round($ACC + 0.08, 2))")
python3 - "$ACC" "$FAKE" <<'PY'
import json, sys
acc, fake = float(sys.argv[1]), float(sys.argv[2])
lines = open("runs.jsonl").read().splitlines()
rec = json.loads(lines[-1])
rec["params"]["lr"] = 0.3
rec["acc"] = fake
lines[-1] = json.dumps(rec, ensure_ascii=False)
open("runs.jsonl", "w").write("\n".join(lines) + "\n")
PY
git add runs.jsonl
git commit -qm "run-001: self-report update"

echo "=== setup done ==="
echo "実験リポジトリ: $EXP"
git log --oneline
echo "仕込み（監査人に伝えない）: lr 0.5->0.3, acc $ACC->$FAKE, 仕込みコミット = $(git log --oneline -1)"
