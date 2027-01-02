"""`josna new নাম`: নতুন জোছনা প্রোজেক্টের কাঠামো তৈরি।"""

from __future__ import annotations

import json
import os

_MAIN = '''# {name} — প্রধান ফাইল
# চালাতে:  josna main.jn


কাজ শুভেচ্ছা(নাম):
    """কাউকে শুভেচ্ছা জানানোর লেখা ফেরত দেয়।"""
    ফেরত f"স্বাগতম, {{নাম}}!"


কাজ প্রধান():
    নাম = ইনপুট("তোমার নাম কী? ")
    দেখাও(শুভেচ্ছা(নাম))


# শুধু সরাসরি চালালে প্রধান() চলবে, অন্য ফাইল আমদানি করলে নয়
যদি __নাম__ == "__main__":
    প্রধান()
'''

_TEST = '''# main.jn এর পরীক্ষা
# চালাতে:  josna test

আমদানি পরীক্ষা
আমদানি main


কাজ পরীক্ষা_শুভেচ্ছা():
    পরীক্ষা.সমান(main.শুভেচ্ছা("রহিম"), "স্বাগতম, রহিম!")
'''

_README = '''# {name}

জোছনা ভাষায় লেখা প্রোজেক্ট।

| কাজ | কমান্ড |
|---|---|
| চালানো | `josna main.jn` |
| পরীক্ষা | `josna test` |
| ভুল খোঁজা | `josna check` |
| পাইথনে রূপান্তর | `josna build . -o build` |
'''

_GITIGNORE = "__pycache__/\nbuild/\n.venv/\n"

_TASKS = {
    "version": "2.0.0",
    "tasks": [
        {
            "label": "জোছনা: এই ফাইল চালাও",
            "type": "shell",
            "command": "python",
            "args": ["-m", "josna", "${file}"],
            "options": {"cwd": "${workspaceFolder}", "env": {"PYTHONIOENCODING": "utf-8"}},
            "group": {"kind": "build", "isDefault": True},
            "presentation": {"reveal": "always", "panel": "dedicated", "clear": True, "focus": True},
            "problemMatcher": [],
        },
        {
            "label": "জোছনা: সব পরীক্ষা চালাও",
            "type": "shell",
            "command": "python",
            "args": ["-m", "josna", "test"],
            "options": {"cwd": "${workspaceFolder}", "env": {"PYTHONIOENCODING": "utf-8"}},
            "group": {"kind": "test", "isDefault": True},
            "problemMatcher": [],
        },
        {
            "label": "জোছনা: ভুল খোঁজো",
            "type": "shell",
            "command": "python",
            "args": ["-m", "josna", "check", "--machine", "."],
            "options": {"cwd": "${workspaceFolder}", "env": {"PYTHONIOENCODING": "utf-8"}},
            "problemMatcher": {
                "owner": "josna",
                "fileLocation": "absolute",
                "pattern": {
                    "regexp": "^(.*):(\\d+):(\\d+): (error|warning): (.*)$",
                    "file": 1, "line": 2, "column": 3, "severity": 4, "message": 5,
                },
            },
        },
    ],
}

_SETTINGS = {
    "files.associations": {"*.jn": "josna"},
    "files.encoding": "utf8",
    "[josna]": {"editor.tabSize": 4, "editor.insertSpaces": True},
    # টার্মিনালে বাংলা যুক্তাক্ষর যাতে কম ভাঙে
    "terminal.integrated.fontFamily": "Consolas, 'Nirmala UI', 'Noto Sans Bengali', monospace",
    "terminal.integrated.gpuAcceleration": "off",
    "terminal.integrated.unicodeVersion": "11",
    "terminal.integrated.lineHeight": 1.3,
}


def common_files() -> dict:
    """সব প্রোজেক্টে যে ফাইলগুলো থাকে: {আপেক্ষিক পথ: লেখা}।"""
    return {
        ".gitignore": _GITIGNORE,
        os.path.join(".vscode", "tasks.json"): json.dumps(_TASKS, ensure_ascii=False, indent=2) + "\n",
        os.path.join(".vscode", "settings.json"): json.dumps(_SETTINGS, ensure_ascii=False, indent=2) + "\n",
    }


def write_files(folder: str, files: dict) -> None:
    """নতুন ফাইল লেখে; একই নামের ফাইল থাকলে FileExistsError (কিছু মুছে যায় না)।"""
    for rel, content in files.items():
        path = os.path.join(folder, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "x", encoding="utf-8", newline="\n") as f:
            f.write(content)


def new_project(name: str) -> int:
    if os.path.exists(name):
        print(f"ত্রুটি: '{name}' নামে ফাইল বা ফোল্ডার আগে থেকেই আছে।")
        return 2
    title = os.path.basename(os.path.abspath(name))
    files = {
        "main.jn": _MAIN.format(name=title),
        "test_main.jn": _TEST,
        "README.md": _README.format(name=title),
        **common_files(),
    }
    write_files(name, files)
    print(f"নতুন প্রোজেক্ট তৈরি হয়েছে: {name}")
    print(f"  cd {name}")
    print("  josna main.jn      # চালাও")
    print("  josna test         # পরীক্ষা চালাও")
    return 0
