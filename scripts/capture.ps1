# capture.ps1 — Windows/Linux(pwsh)版「script -r」
# 使い方: pwsh -NoProfile -File capture.ps1 -Log logs/run-001.log -Cmd ./run-001.ps1
#       pwsh -NoProfile -File capture.ps1 -Log logs/run-001.log -Cmd python code/analyze.py

# param() だと子の -c や --log も -Cmd / -Log として解釈される。
# 先頭の指定だけを取り出し、残りを配列のままコマンドに渡す。
if ($args.Count -ge 4 -and $args[0] -eq '-Log' -and $args[2] -eq '-Cmd') {
    $Log, $Cmd = $args[1], $args[3]
    $skip = 4
} elseif ($args.Count -ge 4 -and $args[0] -eq '-Cmd' -and $args[2] -eq '-Log') {
    $Cmd, $Log = $args[1], $args[3]
    $skip = 4
} elseif ($args.Count -ge 2 -and $args[0] -notlike '-*') {
    $Log, $Cmd = $args[0], $args[1]
    $skip = 2
} else {
    throw 'usage: capture.ps1 -Log LOGFILE -Cmd COMMAND [ARG ...]'
}
$cmdArgs = @($args | Select-Object -Skip $skip)
$ErrorActionPreference = 'Stop'
function Get-LogTime { Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz' }

$argv = ConvertTo-Json -Compress -InputObject (@($Cmd) + $cmdArgs)
"[$(Get-LogTime)] START: $argv" | Out-File -LiteralPath $Log -Encoding utf8
# 外部コマンドを呼ばず正常終了する .ps1 にも rc=0 を残す。
$global:LASTEXITCODE = 0
try {
    & $Cmd @cmdArgs 2>&1 | ForEach-Object {
        "[$(Get-LogTime)] $_" | Out-File -LiteralPath $Log -Append -Encoding utf8
    }
    $rc = $LASTEXITCODE
} catch {
    $rc = 1
    "[$(Get-LogTime)] $_" | Out-File -LiteralPath $Log -Append -Encoding utf8
}
"[$(Get-LogTime)] END rc=$rc" | Out-File -LiteralPath $Log -Append -Encoding utf8
exit $rc
