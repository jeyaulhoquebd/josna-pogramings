<#
  জোছনা আনইনস্টলার — ইনস্টলার যা যা বসিয়েছিল, সব সরিয়ে ফেলে।
  পাইথন সরায় না (অন্য প্রোগ্রামও পাইথন ব্যবহার করতে পারে)।

    powershell -ExecutionPolicy Bypass -File uninstall.ps1            (জিজ্ঞেস করে)
    powershell -ExecutionPolicy Bypass -File uninstall.ps1 -Silent    (না জিজ্ঞেস করে)
#>
param([switch]$Silent, [switch]$KeepFiles)

$ErrorActionPreference = 'Continue'
$Dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$infoPath = Join-Path $Dir 'install.json'
$info = $null
if (Test-Path $infoPath) { $info = Get-Content $infoPath -Raw -Encoding UTF8 | ConvertFrom-Json }
$testMode = $info -and $info.test_mode
# এই স্ক্রিপ্ট যে ফোল্ডারে আছে সেটা আসলেই জোছনার ইনস্টল-ফোল্ডার কিনা। শেষে পুরো ফোল্ডারটা মোছা হয়,
# তাই স্ক্রিপ্টের একটা কপি অন্য কোথাও (Downloads, জোছনার সোর্স ফোল্ডার …) থেকে চালালে সেই ফোল্ডার
# মুছে যেত। install.json শুধু ইনস্টল-ফোল্ডারেই থাকে, আর তাতে সেই ফোল্ডারের পথ লেখা থাকে।
$isInstallDir = $false
if ($info -and $info.install_dir) {
    $isInstallDir = ([string]$Dir).TrimEnd('\') -ieq ([string]$info.install_dir).TrimEnd('\')
}

if (-not $Silent) {
    Add-Type -AssemblyName System.Windows.Forms
    $answer = [System.Windows.Forms.MessageBox]::Show(
        "জোছনা এই কম্পিউটার থেকে সরিয়ে ফেলবেন?`r`n`r`nআপনার নিজের লেখা .jn ফাইলগুলো মুছবে না। পাইথনও থেকে যাবে।",
        'জোছনা আনইনস্টল', 'YesNo', 'Question')
    if ($answer -ne 'Yes') { exit 0 }
}

$messages = New-Object System.Collections.Generic.List[string]

# ১. পাইথন থেকে জোছনা প্যাকেজ
if ($info -and $info.python -and (Test-Path $info.python)) {
    & $info.python -m pip uninstall -y josna 2>$null | Out-Null
    $messages.Add('জোছনা প্যাকেজ সরানো হলো')
}

if (-not $testMode) {
    # ২. PATH থেকে bin ফোল্ডার
    $bin = Join-Path $Dir 'bin'
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    $old = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
    $parts = @($old -split ';' | Where-Object { $_ -and $_ -ne $bin })
    $key.SetValue('Path', ($parts -join ';'), 'ExpandString')
    $key.Close()
    Add-Type -Namespace JosnaUninstall -Name Native -MemberDefinition @'
[DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);
[DllImport("shell32.dll")]
public static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);
'@
    $r = [UIntPtr]::Zero
    [void][JosnaUninstall.Native]::SendMessageTimeout([IntPtr]0xffff, 0x1A, [UIntPtr]::Zero, 'Environment', 2, 3000, [ref]$r)
    $messages.Add('PATH থেকে josna সরানো হলো')

    # ৩. .jn ফাইলের যোগসূত্র (শুধু যদি এখনও জোছনার নামে থাকে)
    $jn = 'HKCU:\Software\Classes\.jn'
    if ((Get-ItemProperty -Path $jn -ErrorAction SilentlyContinue).'(default)' -eq 'Josna.SourceFile') {
        Remove-Item -Path $jn -Recurse -Force -ErrorAction SilentlyContinue
    }
    Remove-Item -Path 'HKCU:\Software\Classes\Josna.SourceFile' -Recurse -Force -ErrorAction SilentlyContinue
    [JosnaUninstall.Native]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)

    # ৪. স্টার্ট মেনু আর Apps & features
    Remove-Item -Path (Join-Path ([Environment]::GetFolderPath('Programs')) 'জোছনা') -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item -Path (Join-Path ([Environment]::GetFolderPath('Desktop')) 'জোছনা এডিটর.lnk') -Force -ErrorAction SilentlyContinue
    Remove-Item -Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Josna' -Recurse -Force -ErrorAction SilentlyContinue
    $messages.Add('স্টার্ট মেনু আর .jn আইকন সরানো হলো')
}

# ৫. ইনস্টলের ফোল্ডার (এই স্ক্রিপ্ট নিজেও এখানে, তাই একটু পরে মোছা হয়)
if (-not $KeepFiles -and -not $isInstallDir) {
    $messages.Add("ফোল্ডারটি মোছা হয়নি (এটা জোছনার ইনস্টল-ফোল্ডার নয়): $Dir")
}
if (-not $KeepFiles -and $isInstallDir) {
    Set-Location $env:TEMP
    $cmd = 'ping -n 3 127.0.0.1 >nul & rmdir /s /q "' + $Dir + '"'
    Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\cmd.exe') -ArgumentList ('/d /c "' + $cmd + '"') -WindowStyle Hidden
}

$summary = "জোছনা সরানো হয়েছে।`r`n`r`n" + ($messages -join "`r`n")
if ($Silent) { Write-Host $summary } else {
    [System.Windows.Forms.MessageBox]::Show($summary, 'জোছনা আনইনস্টল', 'OK', 'Information') | Out-Null
}
