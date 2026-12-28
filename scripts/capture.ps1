# capture.ps1 — Windows/Linux(pwsh)版「script -r」。各runは run-NNN.ps1 として置く
# 使い方: pwsh -NoProfile -File capture.ps1 -Log logs/run-001.log -Cmd ./run-001.ps1
# 注意: 行のタイムスタンプは $$(Ts) による（DEMO_REPORT掲載の初期版は "[(Ts)]" が
#       補間されずリテラルになるバグがあった。このファイル版が正しい）。
param([string]$Log, [string]$Cmd)
function Ts { "{0:yyyy-MM-dd HH:mm:ss zzz}" -f (Get-Date) }
"[$(Ts)] START: $Cmd" | Out-File -FilePath $Log -Encoding utf8
& $Cmd 2>&1 | ForEach-Object { "[$(Ts)] $_" | Out-File -FilePath $Log -Append -Encoding utf8 }
"[$(Ts)] END rc=$LASTEXITCODE" | Out-File -FilePath $Log -Append -Encoding utf8
