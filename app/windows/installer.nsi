; Installer Windows di Inventario Interno (NSIS 3)
; Compilazione: makensis -DBUILD=<cartella preparata da build_installer.sh> -DVERSIONE=3.0 installer.nsi

Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel admin
ManifestDPIAware true

!ifndef VERSIONE
  !define VERSIONE "3.0.0"
!endif
!define NOME "Inventario Interno"
!ifndef EDITORE
  !define EDITORE "Inventario Interno"
!endif
!define CHIAVE_DISINST "Software\Microsoft\Windows\CurrentVersion\Uninstall\InventarioInterno"

Name "${NOME}"
OutFile "${BUILD}\InventarioInterno-Setup-${VERSIONE}.exe"
InstallDir "C:\InventarioInterno"
InstallDirRegKey HKLM "Software\InventarioInterno" "InstallDir"
BrandingText "${NOME} ${VERSIONE}"
ShowInstDetails show
ShowUninstDetails show

VIProductVersion "${VERSIONE}.0"
VIAddVersionKey /LANG=1040 "ProductName" "${NOME}"
VIAddVersionKey /LANG=1040 "FileDescription" "Installazione di ${NOME}"
VIAddVersionKey /LANG=1040 "FileVersion" "${VERSIONE}"
VIAddVersionKey /LANG=1040 "ProductVersion" "${VERSIONE}"
VIAddVersionKey /LANG=1040 "LegalCopyright" "Software gratuito - ${EDITORE}"
VIAddVersionKey /LANG=1040 "CompanyName" "${EDITORE}"

!include "MUI2.nsh"
!include "nsDialogs.nsh"
!include "LogicLib.nsh"
!include "x64.nsh"

Var Porta
Var Auto
Var Firewall
Var CtrlPorta
Var CtrlAuto
Var CtrlFirewall
Var IndirizzoRete
Var PS

!define MUI_ABORTWARNING
!define MUI_ICON "${NSISDIR}\Contrib\Graphics\Icons\modern-install.ico"
!define MUI_UNICON "${NSISDIR}\Contrib\Graphics\Icons\modern-uninstall.ico"

!define MUI_WELCOMEPAGE_TITLE "Installazione di ${NOME}"
!define MUI_WELCOMEPAGE_TEXT "Questa procedura installa ${NOME} ${VERSIONE} su questo computer, insieme a Python e alle librerie necessarie.$\r$\n$\r$\nAl termine il programma sarà raggiungibile dal browser di questo PC e degli altri PC della stessa rete.$\r$\n$\r$\nNon serve una connessione a internet: Python è già incluso.$\r$\n$\r$\nSe stai aggiornando una versione precedente, i dati esistenti vengono mantenuti."
!insertmacro MUI_PAGE_WELCOME

!define MUI_LICENSEPAGE_CHECKBOX
!define MUI_LICENSEPAGE_CHECKBOX_TEXT "Ho letto e accetto la licenza e l'informativa sul conteggio anonimo"
!define MUI_LICENSEPAGE_TEXT_TOP "Leggi la licenza d'uso e l'informativa. Per installare devi accettarle."
!insertmacro MUI_PAGE_LICENSE "${BUILD}\LICENZA.txt"

!define MUI_DIRECTORYPAGE_TEXT_TOP "Scegli la cartella in cui installare ${NOME}. Nella sottocartella $\"dati$\" verranno salvati database, verbali firmati e backup.$\r$\n$\r$\nSi consiglia un percorso semplice come C:\InventarioInterno."
!insertmacro MUI_PAGE_DIRECTORY

Page custom PaginaOpzioni PaginaOpzioniEsci

!insertmacro MUI_PAGE_INSTFILES

!define MUI_FINISHPAGE_TITLE "Installazione completata"
!define MUI_FINISHPAGE_TEXT "${NOME} è installato e in funzione.$\r$\n$\r$\nSu questo PC:  http://localhost:$Porta$\r$\nDagli altri PC della rete:  http://$IndirizzoRete:$Porta$\r$\n$\r$\nAl primo accesso ti verrà chiesto di creare l'utente amministratore. Trovi i comandi nel menu Start, cartella $\"${NOME}$\"."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Apri ${NOME} nel browser"
!define MUI_FINISHPAGE_RUN_FUNCTION ApriBrowser
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\Istruzioni.html"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Leggi le istruzioni (accesso dalla rete, backup, aggiornamenti)"
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "Italian"

; ------------------------------------------------------------------ pagina opzioni
Function .onInit
  ${IfNot} ${RunningX64}
    MessageBox MB_ICONSTOP "${NOME} richiede Windows a 64 bit."
    Abort
  ${EndIf}
  StrCpy $Porta "8080"
  StrCpy $Auto ${BST_CHECKED}
  StrCpy $Firewall ${BST_CHECKED}
  StrCpy $IndirizzoRete "INDIRIZZO-DI-QUESTO-PC"
  ; PowerShell a 64 bit anche se l'installer è a 32 bit
  ${If} ${FileExists} "$WINDIR\SysNative\WindowsPowerShell\v1.0\powershell.exe"
    StrCpy $PS "$WINDIR\SysNative\WindowsPowerShell\v1.0\powershell.exe"
  ${Else}
    StrCpy $PS "$WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe"
  ${EndIf}
FunctionEnd

Function PaginaOpzioni
  !insertmacro MUI_HEADER_TEXT "Opzioni di rete e avvio" "Come raggiungere ${NOME} dagli altri PC"
  nsDialogs::Create 1018
  Pop $0
  ${NSD_CreateLabel} 0 0 100% 24u "Gli altri PC della rete apriranno il programma all'indirizzo http://IP-DI-QUESTO-PC:PORTA. Se non sai cosa scegliere lascia i valori proposti."
  Pop $0
  ${NSD_CreateLabel} 0 32u 60u 12u "Porta:"
  Pop $0
  ${NSD_CreateNumber} 62u 30u 50u 12u "$Porta"
  Pop $CtrlPorta
  ${NSD_CreateCheckbox} 0 54u 100% 12u "Avvia automaticamente all'accensione del PC (anche senza accedere a Windows)"
  Pop $CtrlAuto
  ${NSD_SetState} $CtrlAuto $Auto
  ${NSD_CreateCheckbox} 0 72u 100% 12u "Consenti l'accesso dagli altri PC della rete (regola nel Firewall di Windows)"
  Pop $CtrlFirewall
  ${NSD_SetState} $CtrlFirewall $Firewall
  ${NSD_CreateLabel} 0 94u 100% 36u "Il PC su cui installi deve restare acceso mentre gli altri lavorano. La regola del firewall vale per le reti private e aziendali: se la rete di questo PC è impostata come $\"pubblica$\", cambiala in $\"privata$\" (vedi Istruzioni)."
  Pop $0
  nsDialogs::Show
FunctionEnd

Function PaginaOpzioniEsci
  ${NSD_GetText} $CtrlPorta $Porta
  ${NSD_GetState} $CtrlAuto $Auto
  ${NSD_GetState} $CtrlFirewall $Firewall
  ${If} $Porta < 1024
  ${OrIf} $Porta > 65535
    MessageBox MB_ICONEXCLAMATION "Inserisci una porta tra 1024 e 65535 (consigliata 8080)."
    Abort
  ${EndIf}
FunctionEnd

Function ApriBrowser
  ExecShell "open" "http://localhost:$Porta"
FunctionEnd

!macro Servizio AZIONE EXTRA
  nsExec::ExecToLog '"$PS" -NoProfile -ExecutionPolicy Bypass -File "$INSTDIR\strumenti\servizio.ps1" -Azione ${AZIONE} -Cartella "$INSTDIR" ${EXTRA}'
  Pop $0
!macroend

; ------------------------------------------------------------------ installazione
Section "Installa"
  SetShellVarContext all
  SetDetailsPrint both

  DetailPrint "Preparazione della cartella $INSTDIR"
  CreateDirectory "$INSTDIR"
  SetOutPath "$INSTDIR\strumenti"
  File "${BUILD}\strumenti\*.*"
  ${If} ${FileExists} "$INSTDIR\app\app.py"
    DetailPrint "Fermo la versione già installata (i dati vengono mantenuti)"
    !insertmacro Servizio "ferma" ""
    RMDir /r "$INSTDIR\app"
  ${EndIf}

  DetailPrint "Copia del programma"
  SetOutPath "$INSTDIR\app"
  File /r "${BUILD}\app\*.*"
  SetOutPath "$INSTDIR"
  File "${BUILD}\Istruzioni.html"
  CreateDirectory "$INSTDIR\dati"
  ; licenza accettata nella pagina precedente: l'app non la chiede di nuovo
  FileOpen $0 "$INSTDIR\dati\.licenza_accettata" w
  FileWrite $0 "1"
  FileClose $0

  DetailPrint "Installazione di Python 3.12 e delle librerie"
  ${If} ${FileExists} "$INSTDIR\python\python.exe"
    RMDir /r "$INSTDIR\python"
  ${EndIf}
  SetOutPath "$INSTDIR\python"
  File /r "${BUILD}\python\*.*"

  DetailPrint "Configurazione dell'avvio automatico e del firewall"
  !insertmacro Servizio "installa" '-Porta $Porta -AvvioAutomatico $Auto -Firewall $Firewall'
  ${If} $0 != 0
    MessageBox MB_ICONEXCLAMATION "Il programma è installato ma non è stato possibile configurare l'avvio automatico o il firewall (errore $0).$\r$\n$\r$\nIl dettaglio è nel file $INSTDIR\dati\log\installazione.log: mandalo a chi ti assiste."
  ${EndIf}

  DetailPrint "Attendo che il server sia pronto"
  nsExec::ExecToLog '"$PS" -NoProfile -Command "for ($$i=0; $$i -lt 30; $$i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 2 http://localhost:$Porta/login | Out-Null; Write-Output \"Server pronto\"; exit 0 } catch { Start-Sleep -Seconds 1 } }; Write-Output \"Il server non risponde ancora: guarda dati\log\server.log\"; exit 1"'
  Pop $0

  nsExec::ExecToStack '"$PS" -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $$_.IPAddress -notlike \"127.*\" -and $$_.IPAddress -notlike \"169.254.*\" } | Sort-Object InterfaceMetric | Select-Object -First 1).IPAddress"'
  Pop $0
  Pop $1
  ${If} $0 == 0
  ${AndIf} $1 != ""
    ; toglie l'a capo finale
    StrCpy $IndirizzoRete $1 -2
  ${EndIf}
  DetailPrint "Indirizzo per gli altri PC: http://$IndirizzoRete:$Porta"

  DetailPrint "Creazione dei collegamenti"
  WriteINIStr "$INSTDIR\Apri Inventario.url" "InternetShortcut" "URL" "http://localhost:$Porta"
  CreateDirectory "$SMPROGRAMS\${NOME}"
  CreateShortcut "$SMPROGRAMS\${NOME}\Apri ${NOME}.lnk" "$INSTDIR\Apri Inventario.url"
  CreateShortcut "$SMPROGRAMS\${NOME}\Avvia server.lnk" "$INSTDIR\strumenti\Avvia server.cmd"
  CreateShortcut "$SMPROGRAMS\${NOME}\Ferma server.lnk" "$INSTDIR\strumenti\Ferma server.cmd"
  CreateShortcut "$SMPROGRAMS\${NOME}\Riavvia server.lnk" "$INSTDIR\strumenti\Riavvia server.cmd"
  CreateShortcut "$SMPROGRAMS\${NOME}\Indirizzo di rete.lnk" "$INSTDIR\strumenti\Indirizzo di rete.cmd"
  CreateShortcut "$SMPROGRAMS\${NOME}\Cartella dati.lnk" "$INSTDIR\dati"
  CreateShortcut "$SMPROGRAMS\${NOME}\Reimposta password.lnk" "$INSTDIR\strumenti\Reimposta password.cmd"
  CreateShortcut "$SMPROGRAMS\${NOME}\Istruzioni.lnk" "$INSTDIR\Istruzioni.html"
  CreateShortcut "$SMPROGRAMS\${NOME}\Disinstalla.lnk" "$INSTDIR\Disinstalla.exe"
  CreateShortcut "$DESKTOP\${NOME}.lnk" "$INSTDIR\Apri Inventario.url"

  WriteUninstaller "$INSTDIR\Disinstalla.exe"
  WriteRegStr HKLM "Software\InventarioInterno" "InstallDir" "$INSTDIR"
  WriteRegStr HKLM "${CHIAVE_DISINST}" "DisplayName" "${NOME}"
  WriteRegStr HKLM "${CHIAVE_DISINST}" "DisplayVersion" "${VERSIONE}"
  WriteRegStr HKLM "${CHIAVE_DISINST}" "Publisher" "${EDITORE}"
  WriteRegStr HKLM "${CHIAVE_DISINST}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKLM "${CHIAVE_DISINST}" "UninstallString" '"$INSTDIR\Disinstalla.exe"'
  WriteRegDWORD HKLM "${CHIAVE_DISINST}" "NoModify" 1
  WriteRegDWORD HKLM "${CHIAVE_DISINST}" "NoRepair" 1
  WriteRegDWORD HKLM "${CHIAVE_DISINST}" "EstimatedSize" 65000
SectionEnd

; ------------------------------------------------------------------ disinstallazione
Section "Uninstall"
  SetShellVarContext all
  DetailPrint "Arresto del server e rimozione di avvio automatico e regola firewall"
  !insertmacro Servizio "rimuovi" ""

  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\strumenti"
  Delete "$INSTDIR\Istruzioni.html"
  Delete "$INSTDIR\Apri Inventario.url"
  Delete "$INSTDIR\avvio.cfg"
  Delete "$INSTDIR\Disinstalla.exe"
  RMDir /r "$SMPROGRAMS\${NOME}"
  Delete "$DESKTOP\${NOME}.lnk"
  DeleteRegKey HKLM "${CHIAVE_DISINST}"
  DeleteRegKey HKLM "Software\InventarioInterno"

  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Vuoi eliminare anche i DATI (database, verbali firmati, logo)?$\r$\n$\r$\nScegli No se vuoi reinstallare il programma o conservare l'archivio. La cartella resta in $INSTDIR\dati." IDYES elimina IDNO tieni
  elimina:
    RMDir /r "$INSTDIR\dati"
  tieni:
  RMDir "$INSTDIR"
SectionEnd
