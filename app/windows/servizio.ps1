# Operazioni di sistema per Inventario Interno (chiamato dall'installer e dai collegamenti).
# Uso: servizio.ps1 -Azione installa|avvia|ferma|riavvia|rimuovi -Cartella <percorso> [-Porta 8080] [-AvvioAutomatico 1] [-Firewall 1]
param(
  [Parameter(Mandatory=$true)][string]$Azione,
  [Parameter(Mandatory=$true)][string]$Cartella,
  [int]$Porta = 8080,
  [int]$AvvioAutomatico = 1,
  [int]$Firewall = 1
)
$ErrorActionPreference = "Stop"
$Cartella = (Resolve-Path $Cartella).Path
# registro delle operazioni, utile in caso di problemi
$CartellaLog = Join-Path $Cartella "dati\log"
New-Item -ItemType Directory -Force -Path $CartellaLog | Out-Null
try { Start-Transcript -Path (Join-Path $CartellaLog "installazione.log") -Append | Out-Null } catch {}
trap { Write-Output ("ERRORE: " + $_.Exception.Message); try { Stop-Transcript | Out-Null } catch {}; exit 1 }
$NomeAttivita = "Inventario Interno"

function Ferma {
  try { Stop-ScheduledTask -TaskName $NomeAttivita -ErrorAction SilentlyContinue } catch {}
  Get-CimInstance Win32_Process -Filter "Name='pythonw.exe' OR Name='python.exe'" |
    Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith((Join-Path $Cartella "python"), [StringComparison]::OrdinalIgnoreCase) } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}

switch ($Azione) {
  "installa" {
    Ferma
    Set-Content -Path (Join-Path $Cartella "avvio.cfg") -Encoding UTF8 -Value @("# Impostazioni di avvio (modificabili, poi riavvia il server)", "PORT=$Porta", "HOST=0.0.0.0")
    Unregister-ScheduledTask -TaskName $NomeAttivita -Confirm:$false -ErrorAction SilentlyContinue
    $azioneTask = New-ScheduledTaskAction -Execute (Join-Path $Cartella "python\pythonw.exe") `
                    -Argument ('"' + (Join-Path $Cartella "app\avvio_servizio.py") + '"') -WorkingDirectory (Join-Path $Cartella "app")
    $imp = New-ScheduledTaskSettingsSet -ExecutionTimeLimit ([TimeSpan]::Zero) -RestartCount 999 -RestartInterval (New-TimeSpan -Minutes 1) `
             -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew
    $utente = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
    $trigger = if ($AvvioAutomatico -eq 1) { New-ScheduledTaskTrigger -AtStartup } else { $null }
    if ($trigger) {
      Register-ScheduledTask -TaskName $NomeAttivita -Action $azioneTask -Settings $imp -Principal $utente -Trigger $trigger -Description "Server web Inventario Interno" | Out-Null
    } else {
      Register-ScheduledTask -TaskName $NomeAttivita -Action $azioneTask -Settings $imp -Principal $utente -Description "Server web Inventario Interno" | Out-Null
    }
    Get-NetFirewallRule -DisplayName $NomeAttivita -ErrorAction SilentlyContinue | Remove-NetFirewallRule
    if ($Firewall -eq 1) {
      New-NetFirewallRule -DisplayName $NomeAttivita -Direction Inbound -Protocol TCP -LocalPort $Porta -Action Allow -Profile Domain,Private | Out-Null
      Write-Output "Firewall: porta $Porta aperta per le reti private e di dominio"
    }
    Start-ScheduledTask -TaskName $NomeAttivita
    Write-Output "Server avviato sulla porta $Porta"
  }
  "avvia" { Start-ScheduledTask -TaskName $NomeAttivita }
  "ferma" { Ferma }
  "riavvia" { Ferma; Start-Sleep -Seconds 2; Start-ScheduledTask -TaskName $NomeAttivita }
  "rimuovi" {
    Ferma
    Unregister-ScheduledTask -TaskName $NomeAttivita -Confirm:$false -ErrorAction SilentlyContinue
    Get-NetFirewallRule -DisplayName $NomeAttivita -ErrorAction SilentlyContinue | Remove-NetFirewallRule
  }
  default { throw "Azione sconosciuta: $Azione" }
}
try { Stop-Transcript | Out-Null } catch {}
exit 0
