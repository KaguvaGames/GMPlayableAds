# Builds the project for Windows with Igor, from a copy, and runs the self-test.   Result: <Out>\test.log, ending in RESULT=PASS or FAIL
#   powershell -ExecutionPolicy Bypass -File tools\windows\test.ps1 -Out C:\work [-Runtime 2024.14.4.268]
param([Parameter(Mandatory = $true)][string]$Out, [string]$Runtime = "2024.14.4.268")
$gml = (Get-ChildItem (Join-Path $PSScriptRoot "..\..\source") -Directory -Filter "*_gml").FullName
$rp = "C:\ProgramData\GameMakerStudio2\Cache\runtimes\runtime-$Runtime"
$user = (Get-ChildItem "$env:APPDATA\GameMakerStudio2" -Directory | Where-Object { $_.Name -match "_\d+$" } | Select-Object -First 1).FullName
foreach ($d in "proj", "cache", "temp", "out", "game") { $p = Join-Path $Out $d; if (Test-Path $p) { Remove-Item -Recurse -Force $p } }
New-Item -ItemType Directory -Force "$Out\proj", "$Out\out" | Out-Null
robocopy $gml "$Out\proj" /E /R:2 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null
$yyp = (Get-ChildItem "$Out\proj" -Filter *.yyp).FullName
Push-Location $Out
& "$rp\bin\igor\windows\x64\Igor.exe" -j=4 "/uf=$user" "/rp=$rp" "/project=$yyp" "/cache=$Out\cache" "/temp=$Out\temp" "/of=$Out\out\game.zip" "/tf=$Out\out\game.zip" /runtime=VM /config=Default -- Windows PackageZip *> "$Out\build.log"
Pop-Location
if (-not (Test-Path "$Out\out\game.zip")) { Get-Content "$Out\build.log" | Select-String "error" | Select-Object -First 20; Write-Output "BUILD FAILED"; exit 1 }
Expand-Archive "$Out\out\game.zip" "$Out\game" -Force
$exe = (Get-ChildItem "$Out\game" -Filter *.exe | Select-Object -First 1).FullName
$log = "$Out\test.log"
if (Test-Path $log) { Remove-Item $log }
$p = Start-Process $exe -ArgumentList "-output", "`"$log`"", "-debugoutput", "`"$log`"", "-autotest" -PassThru
if (-not $p.WaitForExit(90000)) { $p.Kill(); Write-Output "the game didn't end" }
Get-Content $log | Select-String "TEST |RESULT=|ERROR" | ForEach-Object { $_.Line }
