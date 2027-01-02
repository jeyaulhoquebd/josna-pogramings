"""উইন্ডোজের জন্য জোছনার ইনস্টলার (JosnaSetup-<সংস্করণ>.exe) বানানো।

চালান (জোছনার মূল ফোল্ডার থেকে, Windows এ):
    python tools/build_installer.py

যা হয়:
  ১. জোছনার পাইথন প্যাকেজ (.whl) বানানো
  ২. VS Code এক্সটেনশন (.vsix) নেওয়া (না থাকলে বানানো)
  ৩. ইনস্টলার স্ক্রিপ্ট (installer/setup.ps1, uninstall.ps1), আইকন আর লোগো একসাথে রাখা
  ৪. উইন্ডোজের নিজস্ব IExpress দিয়ে একটি .exe তে ভরা — কোনো বাড়তি টুল লাগে না
ফল: installer/dist/JosnaSetup-<সংস্করণ>.exe
"""

from __future__ import annotations

import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INSTALLER = os.path.join(ROOT, "installer")
DIST = os.path.join(INSTALLER, "dist")


def version() -> str:
    scope = {}
    with open(os.path.join(ROOT, "josna", "_version.py"), encoding="utf-8") as fh:
        exec(fh.read(), scope)
    return scope["__version__"]


def extension_version() -> str:
    with open(os.path.join(ROOT, "editors", "vscode", "package.json"), encoding="utf-8") as fh:
        return json.load(fh)["version"]


def build_wheel(stage: str) -> str:
    # `build/` ফোল্ডার পাইথনের build প্যাকেজকে ঢেকে দেয়, তাই অন্য ফোল্ডার থেকে চালানো
    subprocess.run([sys.executable, "-m", "pip", "wheel", "--no-deps", "-q", "-w", stage, ROOT],
                   check=True, cwd=tempfile.gettempdir())
    wheels = glob.glob(os.path.join(stage, f"josna-{version()}-*.whl"))
    if not wheels:
        raise SystemExit("জোছনার .whl তৈরি হয়নি")
    return wheels[0]


def vsix_is_current(path: str) -> bool:
    """.vsix এর ভিতরের কোড এখনকার editors/vscode এর সাথে মেলে কিনা।

    শুধু "ফাইলটা আছে" দেখা যথেষ্ট নয়: সংস্করণ না বাড়িয়ে কোড ঠিক করলে পুরনো (ত্রুটিসহ) এক্সটেনশনই
    ইনস্টলারে যেত — নিরাপত্তার একটা সংশোধন ঠিক এভাবেই বাদ পড়েছিল।
    """
    source = os.path.join(ROOT, "editors", "vscode")
    folders = ("", "media", "walkthrough")

    def wanted(name):
        folder = name.rpartition("/")[0]
        return folder in folders[1:] or (not folder and name.endswith((".js", ".py", ".json")))

    try:
        with zipfile.ZipFile(path) as zf:
            packed = {n[len("extension/"):]: zf.read(n).replace(b"\r\n", b"\n") for n in zf.namelist()
                      if n.startswith("extension/") and wanted(n[len("extension/"):])}
    except (OSError, zipfile.BadZipFile):
        return False
    current = {}
    for folder in folders:
        for name in os.listdir(os.path.join(source, folder)):
            rel = f"{folder}/{name}" if folder else name
            if wanted(rel) and os.path.isfile(os.path.join(source, rel)):
                with open(os.path.join(source, rel), "rb") as fh:
                    current[rel] = fh.read().replace(b"\r\n", b"\n")
    return packed == current


def find_vsix() -> str:
    path = os.path.join(ROOT, "editors", f"josna-language-{extension_version()}.vsix")
    if not vsix_is_current(path):
        npx = shutil.which("npx") or shutil.which("npx.cmd")
        if not npx:
            raise SystemExit(f"{path} নেই, আর npx পাওয়া যায়নি (Node.js লাগবে)")
        # ছোট পথের পরিষ্কার কপি থেকে: গভীর ফোল্ডারে vsce নিজের ফাইলই খুঁজে পায় না
        with tempfile.TemporaryDirectory(prefix="josna-vsix-", ignore_cleanup_errors=True) as tmp:
            copy = os.path.join(tmp, "ext")
            shutil.copytree(os.path.join(ROOT, "editors", "vscode"), copy,
                            ignore=shutil.ignore_patterns("__pycache__", "node_modules", "*.vsix"))
            made = os.path.join(tmp, "out.vsix")
            subprocess.run([npx, "--yes", "@vscode/vsce@3", "package", "--allow-missing-repository", "-o", made],
                           check=True, cwd=copy)
            shutil.copy(made, path)
        if not vsix_is_current(path):
            raise SystemExit(f"{path} এ এখনকার কোড নেই")
    return path


def write_script(src: str, dest: str, ver: str) -> None:
    """PowerShell 5.1 BOM ছাড়া UTF-8 ফাইলকে ANSI ধরে পড়ে, তাই বাংলার জন্য BOM দরকার।"""
    with open(src, encoding="utf-8") as fh:
        text = fh.read().replace("__VERSION__", ver)
    with open(dest, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write(text)


SED = """[Version]
Class=IEXPRESS
SEDVersion=3
[Options]
PackagePurpose=InstallApp
ShowInstallProgramWindow=1
HideExtractAnimation=1
UseLongFileName=1
InsideCompressed=0
CAB_FixedSize=0
CAB_ResvCodeSigning=0
RebootMode=N
InstallPrompt=%InstallPrompt%
DisplayLicense=%DisplayLicense%
FinishMessage=%FinishMessage%
TargetName=%TargetName%
FriendlyName=%FriendlyName%
AppLaunched=%AppLaunched%
PostInstallCmd=%PostInstallCmd%
AdminQuietInstCmd=%AdminQuietInstCmd%
UserQuietInstCmd=%UserQuietInstCmd%
SourceFiles=SourceFiles
[Strings]
InstallPrompt=
DisplayLicense=
FinishMessage=
TargetName={target}
FriendlyName=Josna {version} Setup
AppLaunched=cmd /d /c launch.cmd
PostInstallCmd=<None>
AdminQuietInstCmd=
UserQuietInstCmd=
{file_strings}
[SourceFiles]
SourceFiles0={stage}\\
[SourceFiles0]
{file_list}
"""

LAUNCH = (
    "@echo off\r\n"
    "powershell.exe -NoProfile -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File \"%~dp0setup.ps1\" %*\r\n"
)


def set_exe_icon(exe: str, ico: str) -> None:
    """উইন্ডোজের UpdateResource API দিয়ে .exe ফাইলের আইকন বদলানো (কোনো বাড়তি টুল ছাড়া)।"""
    import ctypes
    import struct
    from ctypes import wintypes

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.LoadLibraryExW.restype = wintypes.HMODULE
    k32.LoadLibraryExW.argtypes = [wintypes.LPCWSTR, wintypes.HANDLE, wintypes.DWORD]
    k32.FreeLibrary.argtypes = [wintypes.HMODULE]
    k32.BeginUpdateResourceW.restype = wintypes.HANDLE
    k32.BeginUpdateResourceW.argtypes = [wintypes.LPCWSTR, wintypes.BOOL]
    k32.UpdateResourceW.argtypes = [wintypes.HANDLE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD,
                                    ctypes.c_void_p, wintypes.DWORD]
    k32.EndUpdateResourceW.argtypes = [wintypes.HANDLE, wintypes.BOOL]
    RT_ICON, RT_GROUP_ICON = 3, 14

    # এখনকার প্রধান আইকন-দলের নাম আর ভাষা খুঁজে বের করা (Explorer প্রথমটিই দেখায়)
    names, langs = [], []
    ENUMNAME = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
    ENUMLANG = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p, wintypes.WORD,
                                  ctypes.c_void_p)
    k32.EnumResourceNamesW.argtypes = [wintypes.HMODULE, ctypes.c_void_p, ENUMNAME, ctypes.c_void_p]
    k32.EnumResourceLanguagesW.argtypes = [wintypes.HMODULE, ctypes.c_void_p, ctypes.c_void_p, ENUMLANG,
                                           ctypes.c_void_p]
    module = k32.LoadLibraryExW(exe, None, 0x2)  # LOAD_LIBRARY_AS_DATAFILE
    if not module:
        raise OSError(ctypes.get_last_error(), "exe খোলা যায়নি")
    try:
        k32.EnumResourceNamesW(module, ctypes.c_void_p(RT_GROUP_ICON),
                               ENUMNAME(lambda h, t, name, p: names.append(name) or False), None)
        if names:
            k32.EnumResourceLanguagesW(module, ctypes.c_void_p(RT_GROUP_ICON), ctypes.c_void_p(names[0]),
                                       ENUMLANG(lambda h, t, n, lang, p: langs.append(lang) or False), None)
    finally:
        k32.FreeLibrary(module)
    group_name = names[0] if names and names[0] < 0x10000 else 1  # সংখ্যার নাম হলে সেটাই
    lang = langs[0] if langs else 1033

    with open(ico, "rb") as fh:
        data = fh.read()
    count = struct.unpack("<HHH", data[:6])[2]
    images, group = [], struct.pack("<HHH", 0, 1, count)
    for i in range(count):
        w, h, colors, res, planes, bits, size, offset = struct.unpack("<BBBBHHII", data[6 + 16 * i:22 + 16 * i])
        res_id = 101 + i
        images.append((res_id, data[offset:offset + size]))
        group += struct.pack("<BBBBHHIH", w, h, colors, res, planes, bits, size, res_id)

    handle = k32.BeginUpdateResourceW(exe, False)
    if not handle:
        raise OSError(ctypes.get_last_error(), "BeginUpdateResource ব্যর্থ")
    for res_id, blob in images:
        buf = ctypes.create_string_buffer(blob, len(blob))
        if not k32.UpdateResourceW(handle, ctypes.c_void_p(RT_ICON), ctypes.c_void_p(res_id), lang, buf, len(blob)):
            raise OSError(ctypes.get_last_error(), "আইকন বসানো যায়নি")
    gbuf = ctypes.create_string_buffer(group, len(group))
    if not k32.UpdateResourceW(handle, ctypes.c_void_p(RT_GROUP_ICON), ctypes.c_void_p(group_name), lang,
                               gbuf, len(group)):
        raise OSError(ctypes.get_last_error(), "আইকন-দল বসানো যায়নি")
    if not k32.EndUpdateResourceW(handle, False):
        raise OSError(ctypes.get_last_error(), "EndUpdateResource ব্যর্থ")


def build() -> str:
    ver = version()
    # প্রতিবার নতুন, শুধু নিজের পড়া-লেখার ফোল্ডার (সবার জানা নামের ফোল্ডারে অন্য কেউ আগে থেকে
    # ফাইল রেখে দিলে সেটা ইনস্টলারের ভিতরে ঢুকে যেতে পারত)
    work = tempfile.mkdtemp(prefix="josna-installer-")
    stage = os.path.join(work, "stage")
    os.makedirs(stage)
    print("১. জোছনার প্যাকেজ বানানো হচ্ছে…")
    wheel = build_wheel(stage)
    print("২. VS Code এক্সটেনশন…")
    shutil.copy(find_vsix(), stage)
    print("৩. ইনস্টলারের ফাইলগুলো…")
    if not os.path.isfile(os.path.join(INSTALLER, "josna.ico")):
        subprocess.run([sys.executable, os.path.join(ROOT, "tools", "make_icons.py")], check=True)
    shutil.copy(os.path.join(INSTALLER, "josna.ico"), stage)
    shutil.copy(os.path.join(ROOT, "docs", "logo.png"), stage)
    shutil.copy(os.path.join(ROOT, "LICENSE"), os.path.join(stage, "LICENSE.txt"))
    write_script(os.path.join(INSTALLER, "setup.ps1"), os.path.join(stage, "setup.ps1"), ver)
    write_script(os.path.join(INSTALLER, "uninstall.ps1"), os.path.join(stage, "uninstall.ps1"), ver)
    with open(os.path.join(stage, "launch.cmd"), "w", encoding="ascii", newline="") as fh:
        fh.write(LAUNCH)

    files = sorted(os.listdir(stage))
    target = os.path.join(stage, f"JosnaSetup-{ver}.exe")
    sed = SED.format(
        target=target, version=ver, stage=stage,
        file_strings="\n".join(f'FILE{i}="{name}"' for i, name in enumerate(files)),
        file_list="\n".join(f"%FILE{i}%=" for i in range(len(files))),
    )
    sed_path = os.path.join(work, "josna-installer.sed")
    with open(sed_path, "w", encoding="mbcs") as fh:
        fh.write(sed)
    print("৪. IExpress দিয়ে .exe বানানো হচ্ছে…")
    iexpress = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "iexpress.exe")
    subprocess.run([iexpress, "/N", "/Q", sed_path], check=True)
    if not os.path.isfile(target):
        raise SystemExit("IExpress .exe বানাতে পারেনি")
    try:
        set_exe_icon(target, os.path.join(INSTALLER, "josna.ico"))
        print("৫. .exe তে জোছনার আইকন বসানো হলো")
    except OSError as e:
        print(f"সতর্কতা: আইকন বসানো যায়নি ({e}); ইনস্টলার তবু ঠিকমতো চলবে")
    os.makedirs(DIST, exist_ok=True)
    final = os.path.join(DIST, os.path.basename(target))
    shutil.copy(target, final)
    sign(final)
    size = os.path.getsize(final) / 1024 / 1024
    print(f"তৈরি হয়েছে: {final} ({size:.1f} MB)")
    print(f"ভিতরে: {', '.join(files)}")
    print(f"(জোছনা {ver}, প্যাকেজ {os.path.basename(wheel)})")
    shutil.rmtree(work, ignore_errors=True)
    return final


def sign(path: str) -> bool:
    """ডিজিটাল স্বাক্ষর — থাকলে "Windows protected your PC" সতর্কবার্তা আর আসে না।

    স্বাক্ষরের সার্টিফিকেট থাকলে পরিবেশ চলকে বলে দিন (না থাকলে ধাপটা বাদ যায়):
      JOSNA_SIGN_PFX       .pfx ফাইলের পথ              JOSNA_SIGN_PASSWORD  তার পাসওয়ার্ড
      অথবা JOSNA_SIGN_THUMBPRINT  (Windows এর সার্টিফিকেট-ভাণ্ডারে বসানো সার্টিফিকেটের thumbprint)
      অথবা JOSNA_SIGN_COMMAND     নিজের পুরো কমান্ড, {file} এর জায়গায় ফাইলের পথ বসে
                                  (যেমন Azure Trusted Signing বা SignPath এর কমান্ড)
    signtool.exe আসে Windows SDK এর সাথে। বিস্তারিত: RELEASING.md
    """
    custom = os.environ.get("JOSNA_SIGN_COMMAND")
    pfx = os.environ.get("JOSNA_SIGN_PFX")
    thumb = os.environ.get("JOSNA_SIGN_THUMBPRINT")
    if not (custom or pfx or thumb):
        print("৬. ডিজিটাল স্বাক্ষর বাদ (সার্টিফিকেট দেওয়া নেই — RELEASING.md দেখুন)")
        return False
    if custom:
        cmd = custom.replace("{file}", f'"{path}"')
        subprocess.run(cmd, shell=True, check=True)
    else:
        signtool = shutil.which("signtool") or _find_signtool()
        if not signtool:
            raise SystemExit("signtool.exe পাওয়া যায়নি। Windows SDK ইনস্টল করুন, অথবা JOSNA_SIGN_COMMAND দিন।")
        cmd = [signtool, "sign", "/fd", "SHA256", "/tr", "http://timestamp.digicert.com", "/td", "SHA256",
               "/d", "জোছনা প্রোগ্রামিং ভাষা"]
        if pfx:
            cmd += ["/f", pfx]
            if os.environ.get("JOSNA_SIGN_PASSWORD"):
                cmd += ["/p", os.environ["JOSNA_SIGN_PASSWORD"]]
        else:
            cmd += ["/sha1", thumb]
        subprocess.run(cmd + [path], check=True)
    print("৬. ডিজিটাল স্বাক্ষর দেওয়া হলো")
    return True


def _find_signtool():
    base = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Windows Kits", "10", "bin")
    found = sorted(glob.glob(os.path.join(base, "*", "x64", "signtool.exe")))
    return found[-1] if found else None


if __name__ == "__main__":
    if os.name != "nt":
        raise SystemExit("এই ইনস্টলার শুধু Windows এ বানানো যায়।")
    build()
