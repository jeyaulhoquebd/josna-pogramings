# সব দৃশ্য রেন্ডার: video/hf/renders/sNN.mp4
param([int[]]$Scenes = @(1..11), [string]$Quality = 'delivery')
$env:Path = [Environment]::GetEnvironmentVariable('Path','User') + ';' + [Environment]::GetEnvironmentVariable('Path','Machine')
Set-Location 'E:\pdf books\josna pograming\video\hf'
New-Item -ItemType Directory -Force renders | Out-Null
foreach ($n in $Scenes) {
    $id = 's{0:D2}' -f $n
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $out = hyperframes render . -c "compositions/$id.html" -o "renders/$id.mp4" -w 4 -q $Quality 2>&1
    $ok = Test-Path "renders/$id.mp4"
    "{0} {1} ({2} s)" -f $id, ($(if ($ok) { 'ok' } else { 'FAILED' })), [math]::Round($sw.Elapsed.TotalSeconds)
    if (-not $ok) { $out | Select-Object -Last 15 }
}
