# ইনস্টলারের দুটো পাতার ছবি তোলা (ভিডিওর জন্য), আলাদা পরীক্ষার ফোল্ডারে — আসল ইনস্টলে হাত না দিয়ে
param([string]$Out)
$root = 'E:\pdf books\josna pograming'
$stage = Join-Path $env:TEMP 'josna-video-installer'
Remove-Item $stage -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force -Path $stage | Out-Null
$utf8bom = New-Object System.Text.UTF8Encoding($true)
foreach ($f in 'setup.ps1', 'uninstall.ps1') {
    $text = [IO.File]::ReadAllText((Join-Path $root "installer\$f"), [Text.Encoding]::UTF8).Replace('__VERSION__', '0.8.0')
    [IO.File]::WriteAllText((Join-Path $stage $f), $text, $utf8bom)
}
Copy-Item (Join-Path $root 'installer\josna.ico') $stage
Copy-Item (Join-Path $root 'docs\logo.png') $stage
Copy-Item (Get-ChildItem (Join-Path $root 'editors') -Filter 'josna-language-*.vsix' | Select-Object -First 1).FullName $stage
$whl = Get-ChildItem 'C:\Users\Lenovo\AppData\Local\Temp\claude\a316deae5e7acc79\695d3239-4885-425e-91a4-2e8549484a25\scratchpad\whl' -Filter 'josna-0.8.0-*.whl' | Select-Object -First 1
Copy-Item $whl.FullName $stage
$installDir = Join-Path $env:TEMP 'josna-video-installdir'
$ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
# ১. প্রথম পাতা
& $ps -NoProfile -ExecutionPolicy Bypass -STA -File (Join-Path $stage 'setup.ps1') -InstallDir $installDir -ScreenshotTo (Join-Path $Out 'installer_page1.png')
# ২. পরীক্ষা মোডে ইনস্টল করে শেষ পাতা (রেজিস্ট্রি, PATH, শর্টকাট বদলায় না)
& $ps -NoProfile -ExecutionPolicy Bypass -STA -File (Join-Path $stage 'setup.ps1') -InstallDir $installDir -TestMode -NoVSCode -NoEditorTools -ScreenshotTo (Join-Path $Out 'installer_done_raw.png')
Get-ChildItem $Out -Filter 'installer_*.png' | Select-Object Name, Length
