@echo off
REM Mostra gli indirizzi con cui gli altri PC della rete raggiungono Inventario Interno
powershell -NoProfile -ExecutionPolicy Bypass -Command "$p='8080'; $c=Join-Path '%~dp0..' 'avvio.cfg'; if (Test-Path $c) { $r = Select-String -Path $c -Pattern '^PORT=(\d+)'; if ($r) { $p = $r.Matches[0].Groups[1].Value } }; Write-Host ''; Write-Host ' Dagli altri PC della rete apri nel browser:'; Write-Host ''; Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.IPAddress -notlike '127.*' -and $_.IPAddress -notlike '169.254.*' } | ForEach-Object { Write-Host ('    http://' + $_.IPAddress + ':' + $p + '    (' + $_.InterfaceAlias + ')') }; Write-Host ''; Write-Host (' Su questo PC:  http://localhost:' + $p); Write-Host ''"
pause
