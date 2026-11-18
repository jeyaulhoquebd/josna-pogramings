# প্রতিটি দৃশ্যের কয়েকটা মুহূর্তের ছবি (যাচাইয়ের জন্য): video/snap/sNN/contact-sheet.jpg
param([int[]]$Scenes = @(1..11))
$env:Path = [Environment]::GetEnvironmentVariable('Path','User') + ';' + [Environment]::GetEnvironmentVariable('Path','Machine')
$hf = 'E:\pdf books\josna pograming\video\hf'
$timing = Get-Content 'E:\pdf books\josna pograming\video\timing.json' -Raw -Encoding UTF8 | ConvertFrom-Json
Set-Location $hf
foreach ($n in $Scenes) {
    $id = 's{0:D2}' -f $n
    $sc = $timing.scenes[$n - 1]
    $dur = $sc.end - $sc.start
    $txt = [IO.File]::ReadAllText("$hf\compositions\$id.html", [Text.Encoding]::UTF8).Replace('../assets/', 'assets/')
    [IO.File]::WriteAllText("$hf\index.html", $txt, (New-Object System.Text.UTF8Encoding($false)))
    $ts = @(); for ($k = 1; $k -le 8; $k++) { $ts += [math]::Round($dur * $k / 9, 2) }
    $at = '--at=' + ($ts -join ',')
    hyperframes snapshot $at --no-end -o "..\snap\$id" 2>&1 | Out-Null
    "$id ok ($([math]::Round($dur,1)) s)"
}
