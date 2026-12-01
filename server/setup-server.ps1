$ErrorActionPreference = "Stop"

$ServerDir = Join-Path $env:LOCALAPPDATA "EaglerMate\server"
$TempDir = Join-Path $env:TEMP ("EaglerMateServer-" + [guid]::NewGuid().ToString("N"))
$Archive = Join-Path $TempDir "server.zip"
$ClientPath = Join-Path $ServerDir "EaglercraftX_1.8_Offline_International.html"

$ServerArchiveUrl = "https://github.com/Eaglercraft-Templates/Eaglercraft-Server-Paper/archive/aa9feab237068076786f8b6268d537c83491ca3c.zip"
$ClientUrl = "https://github.com/Eaglercraft-Archive/unminified-eaglercraft-builds/releases/download/u53/EaglercraftX_1.8_Offline_International.html"
$ClientSha256 = "99ec400989a365f588f1d22ba4c6645619f5b296bf0d9c9005a909e1a8f0c83d"

Write-Host ""
Write-Host "EaglerMate - configuracao do servidor local" -ForegroundColor Cyan
Write-Host "Os arquivos do mundo ficarao em: $ServerDir"
Write-Host "O servidor sera limitado ao proprio notebook (127.0.0.1)."
Write-Host ""

$java = Get-Command java -ErrorAction SilentlyContinue
if (-not $java) {
    throw "Java nao encontrado. Instale um JDK ARM64/Windows 17 ou superior, adicione java ao PATH e execute novamente."
}
$javaInfo = (& java -version 2>&1 | Out-String)
if ($javaInfo -notmatch 'version "(\d+)') {
    throw "Nao foi possivel identificar a versao do Java: $javaInfo"
}
if ([int]$Matches[1] -lt 17) {
    throw "O servidor EaglerXServer requer Java 17 ou superior. Versao encontrada: $($Matches[1])."
}
Write-Host "Java encontrado: $($Matches[1])"

New-Item -ItemType Directory -Force -Path $ServerDir | Out-Null
New-Item -ItemType Directory -Force -Path $TempDir | Out-Null

try {
    if (-not (Test-Path (Join-Path $ServerDir "paper-1.12.2.jar"))) {
        Write-Host "Baixando a distribuicao Paper/EaglerXServer (commit fixado)..."
        Invoke-WebRequest -Uri $ServerArchiveUrl -OutFile $Archive
        Expand-Archive -Path $Archive -DestinationPath $TempDir -Force
        $Extracted = Get-ChildItem -Path $TempDir -Directory | Select-Object -First 1
        if (-not $Extracted -or -not (Test-Path (Join-Path $Extracted.FullName "paper-1.12.2.jar"))) {
            throw "O pacote baixado nao contem paper-1.12.2.jar."
        }
        Copy-Item -Path (Join-Path $Extracted.FullName "*") -Destination $ServerDir -Recurse -Force
    } else {
        Write-Host "Servidor existente encontrado. Mundo e plugins serao preservados."
    }

    if (-not (Test-Path $ClientPath)) {
        Write-Host "Baixando cliente EaglercraftX 1.8 para voce jogar..."
        Invoke-WebRequest -Uri $ClientUrl -OutFile $ClientPath
    }
    $actualHash = (Get-FileHash -Path $ClientPath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $ClientSha256) {
        Remove-Item -Path $ClientPath -Force -ErrorAction SilentlyContinue
        throw "O cliente Eaglercraft baixado falhou na verificacao SHA-256. O arquivo foi descartado."
    }

    $properties = @"
server-ip=127.0.0.1
server-port=25565
online-mode=false
max-players=2
view-distance=4
white-list=false
enable-rcon=false
enable-query=false
motd=EaglerMate - mundo local
level-name=world
gamemode=0
difficulty=1
spawn-monsters=true
spawn-animals=true
spawn-npcs=true
pvp=true
allow-flight=false
"@
    Set-Content -Path (Join-Path $ServerDir "server.properties") -Value $properties -Encoding ASCII

    # Este servidor e exclusivo do computador local; desative a autenticacao
    # adicional por senha para que o bot possa entrar sem uma conta manual.
    $PluginsDir = Join-Path $ServerDir "plugins"
    if (Test-Path $PluginsDir) {
        Get-ChildItem -Path $PluginsDir -Filter "*AuthMe*.jar" -File -ErrorAction SilentlyContinue |
            ForEach-Object {
                Rename-Item -Path $_.FullName -NewName ($_.Name + ".disabled") -Force
            }
    }

    $runBat = @"
@echo off
cd /d "%~dp0"
echo Iniciando Paper 1.12.2 + EaglerXServer...
echo Memoria maxima configurada: 640 MB
java -Xms256M -Xmx640M -XX:+UseG1GC -jar paper-1.12.2.jar nogui
echo.
echo Servidor encerrado.
pause
"@
    Set-Content -Path (Join-Path $ServerDir "run.bat") -Value $runBat -Encoding ASCII

    if (-not (Test-Path (Join-Path $ServerDir "eula.txt"))) {
        Write-Host ""
        Write-Host "Leia a EULA do Minecraft: https://www.minecraft.net/eula"
        $answer = Read-Host "Voce leu e aceita a EULA? Digite S para continuar"
        if ($answer -notmatch '^(s|sim)$') {
            throw "A EULA nao foi aceita. O servidor nao sera iniciado."
        }
        Set-Content -Path (Join-Path $ServerDir "eula.txt") -Value "eula=true" -Encoding ASCII
    }

    Write-Host ""
    Write-Host "Configuracao concluida." -ForegroundColor Green
    Write-Host "Mundo: $ServerDir\world"
    Write-Host "Cliente local: $ClientPath"
    Write-Host "Para iniciar, execute server\start-server.bat no repositorio."
} finally {
    Remove-Item -Path $TempDir -Recurse -Force -ErrorAction SilentlyContinue
}
