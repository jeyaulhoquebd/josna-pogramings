<#
  জোছনা ইনস্টলার (Windows)

  JosnaSetup.exe এর ভিতরের আসল ইনস্টলার। শুধু এই ব্যবহারকারীর জন্য ইনস্টল করে,
  তাই Administrator অনুমতি লাগে না। যা করে:
    ১. পাইথন খোঁজে; না থাকলে python.org থেকে নামিয়ে ইনস্টল করে
    ২. জোছনা ইনস্টল করে, আর `josna` কমান্ড যেকোনো টার্মিনালে চালু করে (PATH)
    ৩. চাইলে এডিটরের সুবিধা (jedi, debugpy) আর এআই লাইব্রেরি নামায়
    ৪. .jn ফাইলে জোছনার আইকন বসায়, ডাবল-ক্লিকে চালানো যায়
    ৫. স্টার্ট মেনুতে শর্টকাট, VS Code এক্সটেনশন, আর "Apps & features" এ আনইনস্টল

  সরাসরি চালানো:
    powershell -ExecutionPolicy Bypass -File setup.ps1                 (জানালাসহ)
    powershell -ExecutionPolicy Bypass -File setup.ps1 -Silent         (জানালা ছাড়া)
    ... -Silent -TestMode -InstallDir C:\temp\josna   (পরীক্ষা: রেজিস্ট্রি, PATH, শর্টকাট বদলায় না)
#>
param(
    [switch]$Silent,
    [switch]$TestMode,
    [string]$InstallDir = "",
    [switch]$WithAI,
    [switch]$NoEditorTools,
    [switch]$NoVSCode,
    [switch]$NoAssociate,
    [switch]$NoShortcuts,
    [string]$ScreenshotTo = ""
)

$ErrorActionPreference = 'Stop'
$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Version = '__VERSION__'
$PythonVersion = '3.13.1'
$PythonUrl = "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe"
if (-not $InstallDir) { $InstallDir = Join-Path $env:LOCALAPPDATA 'Programs\Josna' }
$LogFile = Join-Path $env:TEMP 'josna-setup.log'
$env:PYTHONIOENCODING = 'utf-8'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
Set-Content -Path $LogFile -Value "জোছনা $Version ইনস্টল — $(Get-Date)" -Encoding UTF8

$script:Form = $null
$script:LogBox = $null
$script:StepLabel = $null
$script:Bar = $null

# ─────────────────────────── সাধারণ সহায়ক ───────────────────────────

function Pump {
    if ($script:Form) { [System.Windows.Forms.Application]::DoEvents() }
}

function Write-Log([string]$Text) {
    Add-Content -Path $LogFile -Value $Text -Encoding UTF8
    if ($script:LogBox) {
        $script:LogBox.AppendText($Text + "`r`n")
        Pump
    } elseif (-not $script:Form) {
        Write-Host $Text
    }
}

function Set-Step([string]$Text, [int]$Percent) {
    Write-Log ""
    Write-Log "■ $Text"
    if ($script:StepLabel) { $script:StepLabel.Text = $Text }
    if ($script:Bar) { $script:Bar.Value = [Math]::Min(100, [Math]::Max(0, $Percent)) }
    Pump
}

function Quote([string]$Arg) {
    if ($Arg -match '[\s"]') { return '"' + ($Arg -replace '"', '\"') + '"' }
    return $Arg
}

# একটি প্রোগ্রাম চালাও, জানালা সচল রেখে, আর তার আউটপুট লগে দেখাও
function Invoke-Tool([string]$Exe, [string[]]$Arguments) {
    $out = [IO.Path]::GetTempFileName()
    $err = [IO.Path]::GetTempFileName()
    $argLine = ($Arguments | ForEach-Object { Quote $_ }) -join ' '
    $p = Start-Process -FilePath $Exe -ArgumentList $argLine -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle   # ExitCode পরে পড়ার জন্য দরকার
    $shown = 0
    while (-not $p.HasExited) {
        Pump
        Start-Sleep -Milliseconds 150
        $shown = Show-NewLines $out $shown
    }
    $p.WaitForExit()
    $null = Show-NewLines $out $shown
    $errText = (Get-Content -Path $err -Raw -Encoding UTF8 -ErrorAction SilentlyContinue)
    if ($errText -and $p.ExitCode -ne 0) { Write-Log $errText.Trim() }
    Remove-Item $out, $err -ErrorAction SilentlyContinue
    return $p.ExitCode
}

# cmd.exe দিয়ে একটি কমান্ড-লাইন চালাও (cmd নিজের নিয়মে উদ্ধৃতিচিহ্ন বোঝে, তাই আলাদা)
function Invoke-Cmd([string]$CommandLine) {
    $out = [IO.Path]::GetTempFileName()
    $err = [IO.Path]::GetTempFileName()
    $p = Start-Process -FilePath (Join-Path $env:SystemRoot 'System32\cmd.exe') -ArgumentList ('/d /s /c "' + $CommandLine + '"') `
        -WindowStyle Hidden -PassThru -RedirectStandardOutput $out -RedirectStandardError $err
    $null = $p.Handle
    $shown = 0
    while (-not $p.HasExited) { Pump; Start-Sleep -Milliseconds 150; $shown = Show-NewLines $out $shown }
    $p.WaitForExit()
    $null = Show-NewLines $out $shown
    $errText = (Get-Content -Path $err -Raw -Encoding UTF8 -ErrorAction SilentlyContinue)
    if ($errText -and $p.ExitCode -ne 0) { Write-Log $errText.Trim() }
    Remove-Item $out, $err -ErrorAction SilentlyContinue
    return $p.ExitCode
}

function Show-NewLines([string]$Path, [int]$Seen) {
    $lines = @(Get-Content -Path $Path -Encoding UTF8 -ErrorAction SilentlyContinue)
    for ($i = $Seen; $i -lt $lines.Count; $i++) {
        $line = $lines[$i]
        if ($line -and $line -notmatch '^\s*$' -and $line -notmatch 'notice\]') { Write-Log "   $line" }
    }
    return $lines.Count
}

# ─────────────────────────── পাইথন ───────────────────────────

function Test-Python([string]$Exe) {
    try {
        $info = & $Exe -c "import sys; print(sys.executable); print(int(sys.version_info >= (3, 9))); print(sys.version.split()[0])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $info.Count -ge 3 -and $info[1] -eq '1') {
            return [pscustomobject]@{ Path = $info[0].Trim(); Version = $info[2].Trim() }
        }
    } catch { }
    return $null
}

function Find-Python {
    $candidates = New-Object System.Collections.Generic.List[string]
    $py = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($py) {
        try {
            $exe = & $py.Source -3 -c "import sys; print(sys.executable)" 2>$null
            if ($LASTEXITCODE -eq 0 -and $exe) { $candidates.Add($exe.Trim()) }
        } catch { }
    }
    foreach ($name in 'python.exe', 'python3.exe') {
        Get-Command $name -All -ErrorAction SilentlyContinue | ForEach-Object { $candidates.Add($_.Source) }
    }
    Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA 'Programs\Python') -Filter python.exe -Recurse -Depth 1 -ErrorAction SilentlyContinue |
        Sort-Object FullName -Descending | ForEach-Object { $candidates.Add($_.FullName) }
    foreach ($c in $candidates) {
        $found = Test-Python $c
        if ($found) { return $found }
    }
    return $null
}

function Save-File([string]$Url, [string]$Dest) {
    Write-Log "নামানো হচ্ছে: $Url"
    try {
        $job = Start-BitsTransfer -Source $Url -Destination $Dest -Asynchronous -DisplayName 'Josna' -ErrorAction Stop
        while ($job.JobState -in 'Queued', 'Connecting', 'Transferring', 'TransientError') {
            if ($job.BytesTotal -gt 0 -and $script:StepLabel) {
                $pct = [int](100 * $job.BytesTransferred / $job.BytesTotal)
                $script:StepLabel.Text = "পাইথন নামানো হচ্ছে… $pct%"
            }
            Pump
            Start-Sleep -Milliseconds 200
        }
        if ($job.JobState -eq 'Transferred') { Complete-BitsTransfer $job; return }
        Remove-BitsTransfer $job -ErrorAction SilentlyContinue
    } catch { }
    Invoke-WebRequest -Uri $Url -OutFile $Dest -UseBasicParsing
}

function Install-Python {
    $installer = Join-Path $env:TEMP "python-$PythonVersion-amd64.exe"
    Save-File $PythonUrl $installer
    $sig = Get-AuthenticodeSignature $installer
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'Python Software Foundation') {
        throw "নামানো পাইথন ইনস্টলারের স্বাক্ষর ঠিক নেই, তাই চালানো হলো না।"
    }
    Write-Log "স্বাক্ষর যাচাই হয়েছে: Python Software Foundation"
    $code = Invoke-Tool $installer @('/quiet', 'InstallAllUsers=0', 'PrependPath=1', 'Include_test=0', 'Include_launcher=1')
    Remove-Item $installer -ErrorAction SilentlyContinue
    if ($code -ne 0) { throw "পাইথন ইনস্টল হয়নি (কোড $code)।" }
    $short = ($PythonVersion -split '\.')[0..1] -join ''
    $exe = Join-Path $env:LOCALAPPDATA "Programs\Python\Python$short\python.exe"
    $found = Test-Python $exe
    if (-not $found) { $found = Find-Python }
    if (-not $found) { throw "পাইথন ইনস্টলের পরেও খুঁজে পাওয়া যায়নি।" }
    return $found
}

# ─────────────────────────── রেজিস্ট্রি, PATH, শর্টকাট ───────────────────────────

Add-Type -Namespace JosnaSetup -Name Native -MemberDefinition @'
[DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);
[DllImport("shell32.dll")]
public static extern void SHChangeNotify(int wEventId, uint uFlags, IntPtr dwItem1, IntPtr dwItem2);
'@

function Send-EnvironmentChanged {
    $result = [UIntPtr]::Zero
    [void][JosnaSetup.Native]::SendMessageTimeout([IntPtr]0xffff, 0x1A, [UIntPtr]::Zero, 'Environment', 2, 3000, [ref]$result)
}

function Add-UserPath([string]$Dir) {
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    $old = [string]$key.GetValue('Path', '', 'DoNotExpandEnvironmentNames')
    $parts = @($old -split ';' | Where-Object { $_ })
    if ($parts -notcontains $Dir) {
        $key.SetValue('Path', ((@($parts) + $Dir) -join ';'), 'ExpandString')
        Send-EnvironmentChanged
        Write-Log "PATH এ যোগ হলো: $Dir"
    }
    $key.Close()
}

function Set-RegValue([string]$Path, [string]$Name, $Value, [string]$Type = 'String') {
    if (-not (Test-Path $Path)) { New-Item -Path $Path -Force | Out-Null }
    New-ItemProperty -Path $Path -Name $Name -Value $Value -PropertyType $Type -Force | Out-Null
}

function Find-VSCode {
    $cmd = Get-Command code.cmd -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($base in (Join-Path $env:LOCALAPPDATA 'Programs\Microsoft VS Code'), (Join-Path $env:ProgramFiles 'Microsoft VS Code')) {
        $c = Join-Path $base 'bin\code.cmd'
        if (Test-Path $c) { return $c }
    }
    return $null
}

# শর্টকাট (.lnk) বানানো। WScript.Shell বাংলা নাম/আর্গুমেন্টকে "?????" করে ফেলে, তাই
# উইন্ডোজের ইউনিকোড ইন্টারফেস IShellLinkW সরাসরি ব্যবহার করা হয়।
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
using System.Runtime.InteropServices.ComTypes;
using System.Text;

namespace JosnaSetup {
    [ComImport, Guid("00021401-0000-0000-C000-000000000046")]
    internal class ShellLink { }

    [ComImport, InterfaceType(ComInterfaceType.InterfaceIsIUnknown), Guid("000214F9-0000-0000-C000-000000000046")]
    internal interface IShellLinkW {
        void GetPath([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszFile, int cch, IntPtr pfd, uint fFlags);
        void GetIDList(out IntPtr ppidl);
        void SetIDList(IntPtr pidl);
        void GetDescription([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszName, int cch);
        void SetDescription([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetWorkingDirectory([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszDir, int cch);
        void SetWorkingDirectory([MarshalAs(UnmanagedType.LPWStr)] string pszDir);
        void GetArguments([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszArgs, int cch);
        void SetArguments([MarshalAs(UnmanagedType.LPWStr)] string pszArgs);
        void GetHotkey(out short pwHotkey);
        void SetHotkey(short wHotkey);
        void GetShowCmd(out int piShowCmd);
        void SetShowCmd(int iShowCmd);
        void GetIconLocation([Out, MarshalAs(UnmanagedType.LPWStr)] StringBuilder pszIconPath, int cch, out int piIcon);
        void SetIconLocation([MarshalAs(UnmanagedType.LPWStr)] string pszIconPath, int iIcon);
        void SetRelativePath([MarshalAs(UnmanagedType.LPWStr)] string pszPathRel, uint dwReserved);
        void Resolve(IntPtr hwnd, uint fFlags);
        void SetPath([MarshalAs(UnmanagedType.LPWStr)] string pszFile);
    }

    public static class Shortcut {
        public static void Create(string path, string target, string arguments, string workDir, string icon, string description) {
            IShellLinkW link = (IShellLinkW)new ShellLink();
            link.SetPath(target);
            link.SetArguments(arguments);
            link.SetWorkingDirectory(workDir);
            link.SetIconLocation(icon, 0);
            link.SetDescription(description);
            ((IPersistFile)link).Save(path, false);
            Marshal.ReleaseComObject(link);
        }
    }
}
'@

function New-Shortcut([string]$Path, [string]$Target, [string]$Arguments, [string]$Description) {
    try {
        [JosnaSetup.Shortcut]::Create($Path, $Target, $Arguments, [Environment]::GetFolderPath('MyDocuments'),
            (Join-Path $InstallDir 'josna.ico'), $Description)
    } catch {
        # একটি শর্টকাট না হলেও বাকি ইনস্টল থামবে না
        Write-Log ("সতর্কতা: শর্টকাট বানানো যায়নি — " + [IO.Path]::GetFileName($Path) + ": " + $_.Exception.Message)
    }
}

# ─────────────────────────── মূল ইনস্টল ───────────────────────────

function Install-Josna($Options) {
    $mode = ''
    if ($TestMode) { $mode = ' (পরীক্ষা মোড: রেজিস্ট্রি, PATH আর শর্টকাট বদলাবে না)' }
    Write-Log "ইনস্টলের জায়গা: $InstallDir$mode"
    New-Item -ItemType Directory -Force -Path $InstallDir, (Join-Path $InstallDir 'bin') | Out-Null

    # ১. পাইথন
    Set-Step 'পাইথন খোঁজা হচ্ছে' 5
    $python = Find-Python
    if ($python) {
        Write-Log "পাইথন পাওয়া গেছে: $($python.Version) — $($python.Path)"
    } elseif ($Options.InstallPython) {
        Set-Step 'পাইথন নামানো ও ইনস্টল হচ্ছে (python.org থেকে)' 8
        $python = Install-Python
        Write-Log "পাইথন ইনস্টল হলো: $($python.Version)"
    } else {
        throw 'পাইথন পাওয়া যায়নি। python.org থেকে পাইথন ইনস্টল করে আবার চালান।'
    }
    $py = $python.Path
    if ($TestMode) {
        # পরীক্ষায় কম্পিউটারের আসল পাইথনে কিছু বসানো হয় না: আলাদা venv
        Set-Step 'পরীক্ষার জন্য আলাদা পাইথন পরিবেশ (venv) তৈরি হচ্ছে' 15
        $venv = Join-Path $InstallDir 'pyenv'
        $code = Invoke-Tool $py @('-m', 'venv', $venv)
        if ($code -ne 0) { throw 'venv তৈরি হয়নি।' }
        $py = Join-Path $venv 'Scripts\python.exe'
    }

    # ২. ফাইল কপি আর জোছনা ইনস্টল
    Set-Step 'জোছনা ইনস্টল হচ্ছে' 30
    foreach ($f in 'josna.ico', 'logo.png', 'uninstall.ps1', 'LICENSE.txt') {
        $src = Join-Path $Here $f
        if (Test-Path $src) { Copy-Item $src (Join-Path $InstallDir $f) -Force }
    }
    $wheel = Get-ChildItem -Path $Here -Filter 'josna-*.whl' | Select-Object -First 1
    if (-not $wheel) { throw 'ইনস্টলারের ভিতরে জোছনার প্যাকেজ (.whl) পাওয়া যায়নি।' }
    $pipArgs = @('-m', 'pip', 'install', '--upgrade', '--force-reinstall', '--no-deps', '--disable-pip-version-check', $wheel.FullName)
    $code = Invoke-Tool $py $pipArgs
    if ($code -ne 0) {
        Write-Log 'সাধারণভাবে হলো না, ব্যবহারকারীর ফোল্ডারে (--user) চেষ্টা করা হচ্ছে…'
        $code = Invoke-Tool $py ($pipArgs[0..2] + '--user' + $pipArgs[3..($pipArgs.Count - 1)])
    }
    if ($code -ne 0) { throw 'জোছনা ইনস্টল হয়নি। উপরের বার্তা দেখুন।' }

    # ৩. বাড়তি লাইব্রেরি (ইন্টারনেট লাগে; না হলেও ইনস্টল থামে না)
    if ($Options.EditorTools) {
        Set-Step 'এডিটরের সুবিধা (সাজেশন আর ডিবাগার) নামানো হচ্ছে' 45
        $code = Invoke-Tool $py @('-m', 'pip', 'install', '--disable-pip-version-check', 'jedi', 'debugpy')
        if ($code -ne 0) { Write-Log 'সতর্কতা: jedi/debugpy নামানো যায়নি — পরে চালান: pip install jedi debugpy' }
    }
    if ($Options.AI) {
        Set-Step 'এআই আর ডেটা লাইব্রেরি নামানো হচ্ছে (কয়েক মিনিট লাগতে পারে)' 55
        $code = Invoke-Tool $py @('-m', 'pip', 'install', '--disable-pip-version-check', 'numpy', 'scikit-learn', 'pandas', 'openpyxl')
        if ($code -ne 0) { Write-Log 'সতর্কতা: এআই লাইব্রেরি নামানো যায়নি — পরে চালান: pip install numpy scikit-learn pandas openpyxl' }
    }

    # ৪. josna কমান্ড
    Set-Step '`josna` কমান্ড তৈরি হচ্ছে' 75
    $bin = Join-Path $InstallDir 'bin'
    $utf8 = New-Object System.Text.UTF8Encoding($false)
    [IO.File]::WriteAllText((Join-Path $bin 'josna.cmd'),
        "@echo off`r`nchcp 65001 >nul`r`nset PYTHONIOENCODING=utf-8`r`n`"$py`" -m josna %*`r`n", $utf8)
    [IO.File]::WriteAllText((Join-Path $bin 'josna-run.cmd'),
        ("@echo off`r`nchcp 65001 >nul`r`nset PYTHONIOENCODING=utf-8`r`ntitle জোছনা - %~nx1`r`ncd /d `"%~dp1`"`r`n" +
         "`"$py`" -m josna `"%~1`"`r`necho.`r`necho ------------------------------------------`r`n" +
         "echo প্রোগ্রাম শেষ। জানালা বন্ধ করতে যেকোনো কী চাপুন...`r`npause >nul`r`n"), $utf8)
    $info = [ordered]@{ version = $Version; python = $py; install_dir = $InstallDir; test_mode = [bool]$TestMode;
                        installed = (Get-Date).ToString('s') }
    [IO.File]::WriteAllText((Join-Path $InstallDir 'install.json'), ($info | ConvertTo-Json), $utf8)
    if (-not $TestMode) { Add-UserPath $bin }

    # ৫. .jn ফাইলের আইকন আর ডাবল-ক্লিক, স্টার্ট মেনু
    $code_cmd = Find-VSCode
    if ($Options.Associate) {
        Set-Step '.jn ফাইলে জোছনার আইকন বসানো হচ্ছে' 82
        if ($TestMode) { Write-Log '(পরীক্ষা মোড: বাদ)' } else {
            $classes = 'HKCU:\Software\Classes'
            Set-RegValue "$classes\.jn" '(default)' 'Josna.SourceFile'
            Set-RegValue "$classes\.jn" 'Content Type' 'text/plain'
            Set-RegValue "$classes\.jn" 'PerceivedType' 'text'
            Set-RegValue "$classes\.jn\ShellNew" 'NullFile' ''
            Set-RegValue "$classes\Josna.SourceFile" '(default)' 'জোছনা প্রোগ্রাম'
            Set-RegValue "$classes\Josna.SourceFile\DefaultIcon" '(default)' (Join-Path $InstallDir 'josna.ico')
            Set-RegValue "$classes\Josna.SourceFile\shell" '(default)' 'open'
            Set-RegValue "$classes\Josna.SourceFile\shell\open" '(default)' 'জোছনায় চালাও'
            Set-RegValue "$classes\Josna.SourceFile\shell\open\command" '(default)' ('"' + (Join-Path $bin 'josna-run.cmd') + '" "%1"')
            if ($code_cmd) {
                $codeExe = Join-Path (Split-Path (Split-Path $code_cmd)) 'Code.exe'
                Set-RegValue "$classes\Josna.SourceFile\shell\edit" '(default)' 'VS Code এ খোলো'
                Set-RegValue "$classes\Josna.SourceFile\shell\edit\command" '(default)' ('"' + $codeExe + '" "%1"')
            } else {
                Set-RegValue "$classes\Josna.SourceFile\shell\edit" '(default)' 'নোটপ্যাডে খোলো'
                Set-RegValue "$classes\Josna.SourceFile\shell\edit\command" '(default)' 'notepad.exe "%1"'
            }
            [JosnaSetup.Native]::SHChangeNotify(0x08000000, 0, [IntPtr]::Zero, [IntPtr]::Zero)
            Write-Log '.jn ফাইল এখন জোছনার চাঁদ-তারা আইকনে দেখাবে; ডাবল-ক্লিক করলে চলবে।'
        }
    }
    if ($Options.Shortcuts) {
        Set-Step 'স্টার্ট মেনুতে শর্টকাট বানানো হচ্ছে' 86
        if ($TestMode) { Write-Log '(পরীক্ষা মোড: বাদ)' } else {
            $menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'জোছনা'
            New-Item -ItemType Directory -Force -Path $menu | Out-Null
            $cmdExe = Join-Path $env:SystemRoot 'System32\cmd.exe'
            $josnaCmd = Join-Path $bin 'josna.cmd'
            # জোছনা এডিটর: pythonw দিয়ে, তাই কোনো কালো জানালা খোলে না — শুধু এডিটর
            $pyw = Join-Path (Split-Path $py) 'pythonw.exe'
            if (-not (Test-Path $pyw)) { $pyw = $py }
            New-Shortcut (Join-Path $menu 'জোছনা এডিটর.lnk') $pyw '-m josna ide' 'জোছনা এডিটর: VS Code এর মতো কোড লেখা, চালানো আর বই'
            New-Shortcut (Join-Path ([Environment]::GetFolderPath('Desktop')) 'জোছনা এডিটর.lnk') $pyw '-m josna ide' 'জোছনা এডিটর: VS Code এর মতো কোড লেখা, চালানো আর বই'
            New-Shortcut (Join-Path $menu 'জোছনা.lnk') $cmdExe "/k `"`"$josnaCmd`"`"" 'জোছনার ইন্টারঅ্যাকটিভ মোড'
            New-Shortcut (Join-Path $menu 'জোছনা পাঠশালা.lnk') $cmdExe "/k `"`"$josnaCmd`" শেখো`"" 'বাংলায় প্রোগ্রামিং আর এআই শেখার পাঠ'
            New-Shortcut (Join-Path $menu 'জোছনা খেলার মাঠ.lnk') $cmdExe "/c `"`"$josnaCmd`" খেলার_মাঠ`"" 'ব্রাউজারে খেলার মাঠ, শব্দকোষ আর পাঠ'
            $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
            New-Shortcut (Join-Path $menu 'জোছনা আনইনস্টল.lnk') $ps ("-NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File `"" + (Join-Path $InstallDir 'uninstall.ps1') + "`"") 'জোছনা সরিয়ে ফেলো'
            Write-Log "স্টার্ট মেনু → জোছনা, আর ডেস্কটপে জোছনা এডিটর"
        }
    }

    # ৬. VS Code এক্সটেনশন
    if ($Options.VSCode) {
        Set-Step 'VS Code এক্সটেনশন বসানো হচ্ছে' 90
        $vsix = Get-ChildItem -Path $Here -Filter 'josna-language-*.vsix' | Select-Object -First 1
        if ($TestMode) { Write-Log '(পরীক্ষা মোড: বাদ)' }
        elseif (-not $code_cmd) { Write-Log 'VS Code পাওয়া যায়নি — পরে VS Code ইনস্টল করে আবার এই ইনস্টলার চালান।' }
        elseif ($vsix) {
            Copy-Item $vsix.FullName (Join-Path $InstallDir $vsix.Name) -Force
            $code = Invoke-Cmd "`"$code_cmd`" --install-extension `"$($vsix.FullName)`" --force"
            if ($code -eq 0) { Write-Log 'VS Code এক্সটেনশন বসানো হলো।' } else { Write-Log 'সতর্কতা: VS Code এক্সটেনশন বসানো যায়নি।' }
        }
    }

    # ৭. Apps & features এ নাম লেখানো (আনইনস্টলের জন্য)
    Set-Step 'আনইনস্টলের ব্যবস্থা হচ্ছে' 96
    if ($TestMode) { Write-Log '(পরীক্ষা মোড: বাদ)' } else {
        $u = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Josna'
        $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
        $un = "`"$ps`" -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File `"" + (Join-Path $InstallDir 'uninstall.ps1') + "`""
        Set-RegValue $u 'DisplayName' 'জোছনা প্রোগ্রামিং ভাষা (Josna)'
        Set-RegValue $u 'DisplayVersion' $Version
        Set-RegValue $u 'Publisher' 'Josna'
        Set-RegValue $u 'DisplayIcon' (Join-Path $InstallDir 'josna.ico')
        Set-RegValue $u 'InstallLocation' $InstallDir
        Set-RegValue $u 'UninstallString' $un
        Set-RegValue $u 'QuietUninstallString' ($un + ' -Silent')
        Set-RegValue $u 'URLInfoAbout' 'https://jeyaulhoque.pages.dev/'
        Set-RegValue $u 'NoModify' 1 'DWord'
        Set-RegValue $u 'NoRepair' 1 'DWord'
        Set-RegValue $u 'EstimatedSize' 2048 'DWord'
    }

    # ৮. শেষ যাচাই
    Set-Step 'সব ঠিক আছে কিনা দেখা হচ্ছে' 98
    $check = Invoke-Cmd ("`"" + (Join-Path $bin 'josna.cmd') + "`" --version")
    if ($check -ne 0) { throw 'জোছনা চালু হলো না। লগ দেখুন: ' + $LogFile }
    Set-Step 'জোছনা ইনস্টল হয়েছে!' 100
}

# ─────────────────────────── জানালা ───────────────────────────

function Show-Wizard {
    Add-Type -AssemblyName System.Windows.Forms, System.Drawing
    [System.Windows.Forms.Application]::EnableVisualStyles()
    $night = [System.Drawing.Color]::FromArgb(15, 27, 56)
    $gold = [System.Drawing.Color]::FromArgb(242, 193, 78)
    $ink = [System.Drawing.Color]::FromArgb(23, 33, 64)
    $muted = [System.Drawing.Color]::FromArgb(90, 101, 133)
    $font = New-Object System.Drawing.Font('Nirmala UI', 10)
    $bold = New-Object System.Drawing.Font('Nirmala UI', 15, [System.Drawing.FontStyle]::Bold)

    $form = New-Object System.Windows.Forms.Form
    $form.Text = "জোছনা $Version ইনস্টল"
    $form.ClientSize = New-Object System.Drawing.Size(760, 500)
    $form.FormBorderStyle = 'FixedDialog'
    $form.MaximizeBox = $false
    $form.StartPosition = 'CenterScreen'
    $form.BackColor = [System.Drawing.Color]::White
    $form.Font = $font
    $form.AutoScaleMode = 'Dpi'
    $ico = Join-Path $Here 'josna.ico'
    if (Test-Path $ico) { $form.Icon = New-Object System.Drawing.Icon($ico) }
    $script:Form = $form

    # বাঁ পাশের রাতের আকাশ
    $side = New-Object System.Windows.Forms.Panel
    $side.Dock = 'Left'; $side.Width = 220; $side.BackColor = $night
    $form.Controls.Add($side)
    $logoPath = Join-Path $Here 'logo.png'
    if (Test-Path $logoPath) {
        $pic = New-Object System.Windows.Forms.PictureBox
        $pic.Image = [System.Drawing.Image]::FromFile($logoPath)
        $pic.SizeMode = 'Zoom'; $pic.Size = New-Object System.Drawing.Size(128, 128)
        $pic.Location = New-Object System.Drawing.Point(46, 48)
        $side.Controls.Add($pic)
    }
    $name = New-Object System.Windows.Forms.Label
    $name.Text = 'জোছনা'; $name.ForeColor = $gold; $name.AutoSize = $false
    $name.Font = New-Object System.Drawing.Font('Nirmala UI', 26, [System.Drawing.FontStyle]::Bold)
    $name.TextAlign = 'MiddleCenter'; $name.Size = New-Object System.Drawing.Size(220, 60)
    $name.Location = New-Object System.Drawing.Point(0, 190)
    $side.Controls.Add($name)
    $tag = New-Object System.Windows.Forms.Label
    $tag.Text = "বাংলায় প্রোগ্রামিং`r`nসংস্করণ $Version"; $tag.ForeColor = [System.Drawing.Color]::FromArgb(169, 179, 211)
    $tag.TextAlign = 'TopCenter'; $tag.Size = New-Object System.Drawing.Size(220, 60)
    $tag.Location = New-Object System.Drawing.Point(0, 252)
    $side.Controls.Add($tag)

    $content = New-Object System.Windows.Forms.Panel
    $content.Location = New-Object System.Drawing.Point(244, 20)
    $content.Size = New-Object System.Drawing.Size(496, 410)
    $form.Controls.Add($content)

    $title = New-Object System.Windows.Forms.Label
    $title.Font = $bold; $title.ForeColor = $ink; $title.AutoSize = $true
    $title.Location = New-Object System.Drawing.Point(0, 0)
    $content.Controls.Add($title)

    # ── পাতা ১: বিকল্প ──
    $page1 = New-Object System.Windows.Forms.Panel
    $page1.Location = New-Object System.Drawing.Point(0, 44); $page1.Size = New-Object System.Drawing.Size(496, 366)
    $content.Controls.Add($page1)
    $intro = New-Object System.Windows.Forms.Label
    $intro.Text = 'জোছনা প্রোগ্রামিং ভাষা এই কম্পিউটারে ইনস্টল হবে। কাজ শেষে যেকোনো টার্মিনালে josna লিখে চালানো যাবে, আর .jn ফাইলে ডাবল-ক্লিক করলেই চলবে।'
    $intro.ForeColor = $muted; $intro.Size = New-Object System.Drawing.Size(490, 48); $intro.Location = New-Object System.Drawing.Point(0, 0)
    $page1.Controls.Add($intro)

    $python = Find-Python
    $vscode = Find-VSCode
    $y = 58
    function Add-Check([string]$Text, [bool]$Checked, [bool]$Enabled = $true) {
        $c = New-Object System.Windows.Forms.CheckBox
        $c.Text = $Text; $c.Checked = $Checked; $c.Enabled = $Enabled
        $c.AutoSize = $false; $c.Size = New-Object System.Drawing.Size(490, 30)
        $c.Location = New-Object System.Drawing.Point(0, $script:y)
        $page1.Controls.Add($c)
        $script:y += 34
        return $c
    }
    $script:y = $y
    if ($python) {
        $pyText = "পাইথন $($python.Version) পাওয়া গেছে ✓"
        $chkPython = Add-Check $pyText $true $false
    } else {
        $chkPython = Add-Check 'পাইথন নেই — python.org থেকে নামিয়ে ইনস্টল করো (~২৭ MB)' $true
    }
    $chkAssoc = Add-Check '.jn ফাইলে জোছনার আইকন, ডাবল-ক্লিকে চালানো' (-not $NoAssociate)
    $chkMenu = Add-Check 'ডেস্কটপে জোছনা এডিটর, স্টার্ট মেনুতে এডিটর, পাঠশালা আর খেলার মাঠ' (-not $NoShortcuts)
    if ($vscode) {
        $chkCode = Add-Check 'VS Code এক্সটেনশন (সাজেশন, লাল দাগে ভুল, ডিবাগার)' (-not $NoVSCode)
    } else {
        $chkCode = Add-Check 'VS Code এক্সটেনশন — VS Code পাওয়া যায়নি' $false $false
    }
    $chkEditor = Add-Check 'এডিটরের সুবিধা: jedi আর debugpy (ইন্টারনেট লাগবে)' (-not $NoEditorTools)
    $chkAI = Add-Check 'এআই আর ডেটা: numpy, scikit-learn, pandas (~১৫০ MB)' ([bool]$WithAI)

    $where = New-Object System.Windows.Forms.Label
    $where.Text = "ইনস্টলের জায়গা: $InstallDir`r`nAdministrator অনুমতি লাগবে না।"
    $where.ForeColor = $muted; $where.Size = New-Object System.Drawing.Size(490, 44)
    $where.Location = New-Object System.Drawing.Point(0, ($script:y + 6))
    $page1.Controls.Add($where)

    # ── পাতা ২: কাজ চলছে / শেষ ──
    $page2 = New-Object System.Windows.Forms.Panel
    $page2.Location = $page1.Location; $page2.Size = $page1.Size; $page2.Visible = $false
    $content.Controls.Add($page2)
    $script:StepLabel = New-Object System.Windows.Forms.Label
    $script:StepLabel.Size = New-Object System.Drawing.Size(490, 26); $script:StepLabel.Location = New-Object System.Drawing.Point(0, 0)
    $page2.Controls.Add($script:StepLabel)
    $script:Bar = New-Object System.Windows.Forms.ProgressBar
    $script:Bar.Size = New-Object System.Drawing.Size(490, 18); $script:Bar.Location = New-Object System.Drawing.Point(0, 30)
    $page2.Controls.Add($script:Bar)
    $box = New-Object System.Windows.Forms.TextBox
    $box.Multiline = $true; $box.ReadOnly = $true; $box.ScrollBars = 'Vertical'; $box.BackColor = [System.Drawing.Color]::FromArgb(247, 248, 252)
    $box.Font = New-Object System.Drawing.Font('Nirmala UI', 9)
    $box.Size = New-Object System.Drawing.Size(490, 300); $box.Location = New-Object System.Drawing.Point(0, 60)
    $page2.Controls.Add($box)

    # ── বোতাম ──
    $ok = New-Object System.Windows.Forms.Button
    $ok.Text = 'ইনস্টল করো'; $ok.Size = New-Object System.Drawing.Size(130, 36)
    $ok.Location = New-Object System.Drawing.Point(610, 448)
    $ok.BackColor = $gold; $ok.FlatStyle = 'Flat'; $ok.FlatAppearance.BorderSize = 0
    $ok.Font = New-Object System.Drawing.Font('Nirmala UI', 10, [System.Drawing.FontStyle]::Bold)
    $form.Controls.Add($ok)
    $cancel = New-Object System.Windows.Forms.Button
    $cancel.Text = 'বাতিল'; $cancel.Size = New-Object System.Drawing.Size(100, 36)
    $cancel.Location = New-Object System.Drawing.Point(500, 448)
    $form.Controls.Add($cancel)
    $openLessons = New-Object System.Windows.Forms.CheckBox
    $openLessons.Text = 'এখনই জোছনা এডিটর খোলো'; $openLessons.Checked = $true; $openLessons.AutoSize = $true
    $openLessons.Location = New-Object System.Drawing.Point(244, 455); $openLessons.Visible = $false
    $form.Controls.Add($openLessons)

    $title.Text = 'জোছনা ইনস্টল করুন'
    $script:state = 'ready'
    $cancel.Add_Click({ $form.Close() })
    $ok.Add_Click({
        if ($script:state -eq 'done') {
            if ($openLessons.Checked -and -not $TestMode) {
                $info = Get-Content -Raw -Encoding UTF8 (Join-Path $InstallDir 'install.json') -ErrorAction SilentlyContinue | ConvertFrom-Json
                $pyw = if ($info -and $info.python) { Join-Path (Split-Path $info.python) 'pythonw.exe' } else { '' }
                if ($pyw -and (Test-Path $pyw)) { Start-Process -FilePath $pyw -ArgumentList '-m', 'josna', 'ide' }
                else { Start-Process -FilePath (Join-Path $InstallDir 'bin\josna.cmd') -ArgumentList 'ide' -WindowStyle Minimized }
            }
            $form.Close(); return
        }
        if ($script:state -ne 'ready') { $form.Close(); return }
        $script:state = 'busy'
        $ok.Enabled = $false; $cancel.Enabled = $false
        $page1.Visible = $false; $page2.Visible = $true
        $title.Text = 'ইনস্টল হচ্ছে…'
        $script:LogBox = $box
        $opts = [pscustomobject]@{
            InstallPython = $chkPython.Checked; Associate = $chkAssoc.Checked; Shortcuts = $chkMenu.Checked
            VSCode = $chkCode.Checked; EditorTools = $chkEditor.Checked; AI = $chkAI.Checked }
        try {
            Install-Josna $opts
            $script:state = 'done'
            $title.Text = 'জোছনা ইনস্টল হয়েছে!'
            Write-Log ''
            Write-Log 'নতুন একটি টার্মিনাল (PowerShell বা cmd) খুলে লিখুন:'
            Write-Log '    josna শেখো        — পাঠশালা'
            Write-Log '    josna ফাইল.jn     — প্রোগ্রাম চালানো'
            Write-Log '    josna ide         — জোছনা এডিটর (ডেস্কটপের শর্টকাটেও)'
            Write-Log '    josna খেলার_মাঠ   — ব্রাউজারে খেলার মাঠ'
            $ok.Text = 'শেষ'; $openLessons.Visible = $true; $cancel.Visible = $false
        } catch {
            $script:state = 'failed'
            $title.Text = 'ইনস্টল শেষ হয়নি'
            $title.ForeColor = [System.Drawing.Color]::FromArgb(192, 57, 43)
            Write-Log ''
            Write-Log ("ত্রুটি: " + $_.Exception.Message)
            Write-Log "পুরো লগ: $LogFile"
            $ok.Text = 'বন্ধ করো'
        }
        $ok.Enabled = $true
    })

    if ($ScreenshotTo) {
        # স্বয়ংক্রিয় পরীক্ষা: জানালার ছবি তুলে বন্ধ
        $timer = New-Object System.Windows.Forms.Timer
        $timer.Interval = 1200
        $timer.Add_Tick({
            $timer.Stop()
            # পরীক্ষা মোডে নিজে থেকেই "ইনস্টল করো" চাপে, তারপর শেষ পাতার ছবি তোলে
            if ($TestMode) { $ok.PerformClick() }
            $bmp = New-Object System.Drawing.Bitmap($form.Width, $form.Height)
            $form.DrawToBitmap($bmp, (New-Object System.Drawing.Rectangle(0, 0, $form.Width, $form.Height)))
            $bmp.Save($ScreenshotTo, [System.Drawing.Imaging.ImageFormat]::Png)
            $form.Close()
        })
        $form.Add_Shown({ $timer.Start() })
    }
    [void]$form.ShowDialog()
}

# ─────────────────────────── শুরু ───────────────────────────

if ($Silent) {
    $opts = [pscustomobject]@{
        InstallPython = $true; Associate = -not $NoAssociate; Shortcuts = -not $NoShortcuts
        VSCode = -not $NoVSCode; EditorTools = -not $NoEditorTools; AI = [bool]$WithAI }
    try {
        Install-Josna $opts
        Write-Log 'নতুন টার্মিনাল খুলে লিখুন:  josna শেখো'
        exit 0
    } catch {
        Write-Log ("ত্রুটি: " + $_.Exception.Message)
        exit 1
    }
} else {
    Show-Wizard
}
