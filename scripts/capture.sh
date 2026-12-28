#!/usr/bin/env sh
# capture.sh — L3 証拠層（Linux）。capture.ps1（Windows）の Linux 対応版。
#
# 使い方:
#   sh capture.sh LOGFILE command [args...]
#   例:  sh capture.sh logs/run-001.log python3 code/analyze.py
#   引数の区切りはそのまま保たれる（空白・引用符を含んでよい）。
#   パイプやリダイレクトを使うときは sh -c '...' で渡す。
#
# 生成物:
#   LOGFILE          — typescript。util-linux(2.2x+) はヘッダに開始 TS（2.23 は旧形式、
#                      2.37+ は ISO）。フッタの rc は 2.23 に無く、2.37/2.39 に
#                      [COMMAND_EXIT_CODE="N"]（実測）。内容部は pty 経由で CRLF。
#   LOGFILE.timing   — ミリ秒タイミング・トレース（--timing= 指定）
#   LOGFILE.stderr   — script 自身の stderr（警告・timing の fallback 先）
#   LOGFILE の最後尾に [capture.sh] trailer を 1 行追記:
#     [capture.sh] start=<ISO8601Z> end=<ISO8601Z> rc=<N> cmd="<cmd>"
#     （開始/終了 TS・rc・cmd はバージョンに依存せず trailer が保証する）
#
# 終了コード: コマンドの rc（-e 利用可なら -e 経由）。-e 無環境では、ログ中の
#             [capture.sh child-rc N] 行から rc を読む（行が無ければ 1）。
#
# 実測（2026-12-28）:
#   util-linux 2.39.3 (Ubuntu 24.04 aarch64, spark1): -e/-T/--timing/banner+footer ok
#   util-linux 2.37.2 (Ubuntu 22.04 x86_64, c3):      -e/--timing= ok（-t FILE は罠）
#   util-linux 2.23.2 (CentOS 7 x86_64, c3 上で単体実行): -e/--timing= ok（banner は旧形式・フッタ無し）
#   coreutils script: 未実測（-e 検出失敗時の fallback 経路。banner 無し想定）
#
# 罠（gotchas 参照）: `-t FILE`（別引数）は util-linux では FILE を typescript と
# 誤認する（timing は stderr 行く）。タイミングは必ず `--timing=FILE` の等号形式で。

set -u
if [ "$#" -lt 2 ]; then
  echo "usage: $0 LOGFILE command [args...]" >&2
  exit 2
fi
log=$1; shift

# 引数を1つずつシェル用にクォートする。$* で連結すると区切りが失われ、
# `sh -c 'exit 3'` が `sh -c exit 3`（rc=0）として実行・記録されてしまう。
quote() {
  case $1 in
    ''|*[!A-Za-z0-9_@%+=:,./-]*)
      printf '%s\n' "$1" | sed "s/'/'\\\\''/g; 1s/^/'/; \$s/\$/'/" ;;
    *) printf '%s\n' "$1" ;;
  esac
}
cmd=
for arg do
  cmd="${cmd:+$cmd }$(quote "$arg")"
done
start=$(date -u +%Y-%m-%dT%H:%M:%S)

HELP=$(script --help 2>&1)
if printf '%s\n' "$HELP" | grep -q -- '-e, --return'; then
  script -q -f -e --timing="$log.timing" -c "$cmd" "$log" 2> "$log.stderr"
  rc=$?
else
  # -e 無し（coreutils < 8.25 等）: rc をコマンド内に埋め込む
  script -q -f --timing="$log.timing" \
    -c "$cmd; __rc=\$?; printf '[capture.sh child-rc %s] %s\n' \"\$__rc\" \"\$(date -u +%Y-%m-%dT%H:%M:%SZ)\"; exit \$__rc" \
    "$log" 2> "$log.stderr"
  rc=$(sed -n 's/^.*\[capture\.sh child-rc \([0-9][0-9]*\)\].*$/\1/p' "$log" | tail -n 1)
  rc=${rc:-1}
fi

printf '[capture.sh] start=%sZ end=%sZ rc=%s cmd="%s"\n' \
  "$start" "$(date -u +%Y-%m-%dT%H:%M:%S)" "$rc" "$cmd" >> "$log"
exit "$rc"
