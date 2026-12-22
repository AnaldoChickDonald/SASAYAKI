param([Parameter(Mandatory=$true)][string]$Zip)
$ErrorActionPreference='Stop'
$zipFile = Get-Item -LiteralPath $Zip
$name = 'SASAYAKI-0.13.1b1-Windows-x64.zip'
if ($zipFile.Name -ne $name) { throw 'Unexpected archive name' }
$manifest = Join-Path $zipFile.DirectoryName 'SHA256SUMS-0.13.1b1.txt'
$hash = (Get-FileHash -LiteralPath $zipFile.FullName -Algorithm SHA256).Hash
if (-not ((Get-Content -LiteralPath $manifest) -contains "$hash  $name")) { throw 'Archive checksum mismatch' }
$work = Join-Path $env:TEMP ('SASAYAKI test ' + [guid]::NewGuid().ToString('N'))
Expand-Archive -LiteralPath $zipFile.FullName -DestinationPath $work
$apps = @(Get-ChildItem -LiteralPath $work -Recurse -Filter SASAYAKI.exe -File)
if ($apps.Count -ne 1) { throw 'Expected one portable app' }
$exe = $apps[0].FullName
foreach ($lang in 'ja','en') {
    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.FileName = $exe
    $start.Arguments = "--self-test --lang=$lang"
    $start.WorkingDirectory = $work
    $start.EnvironmentVariables.Clear()
    foreach ($key in 'SystemRoot','WINDIR','COMSPEC','SystemDrive','PROCESSOR_ARCHITECTURE','NUMBER_OF_PROCESSORS') {
        $start.EnvironmentVariables[$key] = [Environment]::GetEnvironmentVariable($key)
    }
    $start.EnvironmentVariables['PATH'] = "$env:SystemRoot\System32;$env:SystemRoot"
    foreach ($key in 'TEMP','TMP','USERPROFILE','APPDATA','LOCALAPPDATA','HOME') {
        $start.EnvironmentVariables[$key] = $work
    }
    $process = [Diagnostics.Process]::Start($start)
    if (-not $process.WaitForExit(90000)) { throw "Timeout $lang" }
    if ($process.ExitCode -ne 0) { throw "Self-test failed $lang" }
    Write-Output "PASS $lang"
}
Write-Output "Test files left in $work"
