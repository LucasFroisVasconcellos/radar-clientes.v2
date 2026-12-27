# Abre o programa de verdade, passa pelas 12 telas, tira as duas fotos do site e mede tempo e memoria.
# Aperta os botoes pela acessibilidade do Windows: nao usa o mouse e nao precisa de nada dentro do app.
# Antes de abrir, cria um site inventado na pasta de teste, com o Python do projeto.
# Uso: provar.ps1 -Programa <.exe ou .bat> -Dados <pasta de dados de teste> -Telas <pasta das imagens>
param([Parameter(Mandatory)][string]$Programa, [Parameter(Mandatory)][string]$Dados, [Parameter(Mandatory)][string]$Telas)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Drawing
Add-Type -ReferencedAssemblies System.Drawing @"
using System; using System.Drawing; using System.Runtime.InteropServices;
public static class Janela {
  [StructLayout(LayoutKind.Sequential)] struct R { public int e, t, d, b; }
  [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out R r);
  [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint f);
  public static void Foto(IntPtr h, string arquivo) {
    R r; GetWindowRect(h, out r);
    using (var b = new Bitmap(r.d - r.e, r.b - r.t)) { using (var g = Graphics.FromImage(b)) { var dc = g.GetHdc(); PrintWindow(h, dc, 2); g.ReleaseHdc(dc); } b.Save(arquivo); }
  }
}
"@
$env:RADAR2_DADOS = $Dados
New-Item -ItemType Directory -Force $Dados, $Telas | Out-Null
$python = Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"
Push-Location (Join-Path $PSScriptRoot ".."); & $python -m scripts.site_de_prova; $certo = $LASTEXITCODE; Pop-Location; if ($certo) { throw "nao criou o site de prova" }
$A = [System.Windows.Automation.AutomationElement]

function Wait-Until($O, [scriptblock]$Teste, [int]$Segundos = 15) {
  $fim = (Get-Date).AddSeconds($Segundos)
  while ((Get-Date) -lt $fim) { $r = & $Teste; if ($r) { return $r }; Start-Sleep -Milliseconds 50 }
  throw "demorou: $O"
}
function Get-Familia([int]$Id) { $todos = Get-CimInstance Win32_Process; $ids = @($Id); do { $n = $ids.Count; $ids = @($ids + ($todos | Where-Object { $ids -contains $_.ParentProcessId }).ProcessId | Sort-Object -Unique) } while ($ids.Count -gt $n); $todos | Where-Object { $ids -contains $_.ProcessId } }
function Get-Memoria([int]$Id) { $f = (Get-Familia $Id).ProcessId; [math]::Round((Get-CimInstance Win32_PerfFormattedData_PerfProc_Process | Where-Object { $f -contains $_.IDProcess } | Measure-Object WorkingSetPrivate -Sum).Sum / 1MB) }
function Open-Radar {
  $antes = Get-Date; $rel = [Diagnostics.Stopwatch]::StartNew()
  Start-Process -FilePath $Programa -WindowStyle $(if ($Programa -like '*.bat') { 'Hidden' } else { 'Normal' })     # esconde so o console do .bat
  $p = Wait-Until "a janela" { Get-Process | Where-Object { $_.MainWindowTitle -eq "Radar do Cliente" -and $_.StartTime -ge $antes.AddSeconds(-1) } | Select-Object -First 1 }
  try { $raiz = Wait-Until "o menu" { $r = $A::FromHandle($p.MainWindowHandle); if (@(Get-Tipo $r "TabItem").Count -ge 12) { $r } } }     # pergunta de novo: o Qt liga a acessibilidade no primeiro pedido
  catch { Stop-Process -Id $p.Id -Force; throw }
  [pscustomobject]@{ P = $p; Raiz = $raiz; Tempo = [math]::Round($rel.Elapsed.TotalSeconds, 1) }
}
function Get-Tipo($Raiz, [string]$Tipo) { $c = New-Object System.Windows.Automation.PropertyCondition($A::ControlTypeProperty, [System.Windows.Automation.ControlType]::$Tipo); $Raiz.FindAll("Descendants", $c) }
function Invoke-Item2($E) {
  $padrao = $null
  foreach ($t in [System.Windows.Automation.InvokePattern]::Pattern, [System.Windows.Automation.SelectionItemPattern]::Pattern) {
    if ($E.TryGetCurrentPattern($t, [ref]$padrao)) { if ($padrao -is [System.Windows.Automation.InvokePattern]) { $padrao.Invoke() } else { $padrao.Select() }; return }
  }
  throw "nao aperta: $($E.Current.Name)"
}
function Invoke-Botao($Raiz, [string]$Nome) { $b = Wait-Until "botao $Nome" { Get-Tipo $Raiz "Button" | Where-Object { $_.Current.Name -eq $Nome } | Select-Object -First 1 }; Invoke-Item2 $b }

$j = Open-Radar
"1a abertura: $($j.Tempo)s"
$j.P.CloseMainWindow() | Out-Null; if (-not $j.P.WaitForExit(15000)) { throw "nao fechou" }
$j = Open-Radar
"2a abertura: $($j.Tempo)s"
$id = $j.P.Id; $h = $j.P.MainWindowHandle
try {
  $itens = @(Get-Tipo $j.Raiz "TabItem")
  for ($i = 0; $i -lt 11; $i++) {
    Invoke-Item2 $itens[$i]; Start-Sleep -Milliseconds 500
    if ($j.P.HasExited) { throw "fechou sozinho na tela $i" }
    [Janela]::Foto($h, (Join-Path $Telas ("tela-{0:d2}.png" -f $i)))
  }
  "11 telas do menu abertas"
  Invoke-Item2 $itens[11]; foreach ($i in 1, 3) { Invoke-Item2 $itens[$i]; Start-Sleep -Milliseconds 500; [Janela]::Foto($h, (Join-Path $Telas ("tela-{0:d2}-escuro.png" -f $i))) }
  if ((Get-Familia $id).Name -match "QtWebEngine") { throw "o Chromium entrou fora do editor" }
  "memoria fora do editor: $(Get-Memoria $id) MB"
  Invoke-Item2 $itens[5]; Invoke-Botao $j.Raiz "Editar o site de Barbearia Exemplo, Rascunho"
  Wait-Until "o Chromium" { (Get-Familia $id).Name -match "QtWebEngine" } | Out-Null
  Start-Sleep 3
  [Janela]::Foto($h, (Join-Path $Telas "tela-11-editor.png"))
  "memoria com o editor: $(Get-Memoria $id) MB"
  Invoke-Botao $j.Raiz "Enviar"; Start-Sleep 1
  [Janela]::Foto($h, (Join-Path $Telas "tela-12-enviar.png"))
  foreach ($f in "computador", "celular") {
    Invoke-Botao $j.Raiz ("Tirar foto: " + $f.Substring(0, 1).ToUpper() + $f.Substring(1))
    $arq = Join-Path $Dados "fotos\site-1-$f.png"
    Wait-Until "a foto de $f" { (Test-Path $arq) -and (Get-Item $arq).Length -gt 5000 } 25 | Out-Null
    Start-Sleep 1
    $img = [Drawing.Image]::FromFile($arq); "foto de ${f}: $($img.Width)x$($img.Height)"; $img.Dispose()
  }
  "linha do Chromium sem protecao: " + [bool]((Get-Familia $id).CommandLine -match "--no-sandbox")
} finally {
  $filhos = @((Get-Familia $id).ProcessId)
  $j.P.CloseMainWindow() | Out-Null
  if (-not $j.P.WaitForExit(15000)) { "NAO FECHOU: encerrando o processo de teste $id"; Stop-Process -Id $id -Force }
  Start-Sleep 1
  "processos que sobraram: " + @(Get-Process -Id $filhos -ErrorAction SilentlyContinue).Count
}
"PROVA OK"
