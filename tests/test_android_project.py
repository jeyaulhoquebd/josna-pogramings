"""অ্যান্ড্রয়েড প্রকল্পের যাচাই। Android SDK ছাড়াই যা দেখা যায়: XML, নাম-রেফারেন্স, অনুমতি, ওয়ার্কফ্লো।

javac থাকলে ঠিকানা আর শেয়ার-লিংকের জাভা অংশ (Links.java) চালিয়ে পাইথনের সাথে মিলিয়ে দেখা হয়।
"""

from __future__ import annotations

import os
import random
import re
import shutil
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

from josna import share

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT = os.path.join(ROOT, "mobile", "android")
MAIN = os.path.join(PROJECT, "app", "src", "main")
JAVA = os.path.join(MAIN, "java", "dev", "pages", "josna", "app")
ANDROID = "{http://schemas.android.com/apk/res/android}"


def _text(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def _files(folder, suffix):
    return [os.path.join(base, n) for base, _, names in os.walk(folder) for n in names if n.endswith(suffix)]


def _resources():
    """(ধরন, নাম) — প্রকল্পে যেসব রিসোর্স আছে।"""
    found = set()
    for path in _files(os.path.join(MAIN, "res"), ".xml"):
        kind = os.path.basename(os.path.dirname(path)).split("-")[0]
        if kind == "values":
            for item in ET.parse(path).getroot():
                found.add((item.tag, item.get("name")))
        else:
            found.add((kind, os.path.splitext(os.path.basename(path))[0]))
            for item in ET.parse(path).getroot().iter():
                ident = item.get(ANDROID + "id", "")
                if ident.startswith("@+id/"):
                    found.add(("id", ident[5:]))
    return found


class ProjectTest(unittest.TestCase):
    def test_xml_is_well_formed(self):
        files = _files(MAIN, ".xml")
        self.assertGreater(len(files), 8)
        for path in files:
            with self.subTest(path=os.path.relpath(path, ROOT)):
                ET.parse(path)

    def test_manifest_is_strict(self):
        manifest = ET.parse(os.path.join(MAIN, "AndroidManifest.xml")).getroot()
        self.assertEqual([p.get(ANDROID + "name") for p in manifest.findall("uses-permission")],
                         ["android.permission.INTERNET"])
        app = manifest.find("application")
        self.assertEqual(app.get(ANDROID + "usesCleartextTraffic"), "false")
        self.assertEqual(app.get(ANDROID + "allowBackup"), "false")
        exported = [a.get(ANDROID + "name") for a in app if a.get(ANDROID + "exported") == "true"]
        self.assertEqual(exported, [".MainActivity"])

    def test_every_reference_exists(self):
        have = _resources()
        for path in _files(MAIN, ".xml"):
            for kind, name in re.findall(r'"@(string|color|drawable|mipmap|style|menu)/([\w.]+)"', _text(path)):
                self.assertIn((kind, name), have, f"{os.path.basename(path)}: @{kind}/{name}")
        for path in _files(JAVA, ".java"):
            for kind, name in re.findall(r"(?<![\w.])R\.(string|color|menu|id)\.(\w+)", _text(path)):
                self.assertIn((kind, name), have, f"{os.path.basename(path)}: R.{kind}.{name}")

    def test_no_bridge_and_no_file_access(self):
        code = "".join(_text(p) for p in _files(JAVA, ".java"))
        code = re.sub(r"/\*.*?\*/|//[^\n]*", "", code, flags=re.DOTALL)
        self.assertNotIn("addJavascriptInterface", code)
        self.assertNotIn("setAllowUniversalAccessFromFileURLs", code)
        self.assertIn("setAllowFileAccess(false)", code)
        self.assertIn("setAllowContentAccess(false)", code)
        self.assertNotIn("SslErrorHandler", code)

    def test_gradle_settings(self):
        build = _text(PROJECT, "app", "build.gradle")
        for line in ("applicationId 'dev.pages.josna.app'", "namespace 'dev.pages.josna.app'", "minSdk 24"):
            self.assertIn(line, build)
        for skipped in ("'book/**'", "'downloads/**'", "'src/**'", "'build.py'"):
            self.assertIn(skipped, build)
        # সংস্করণ _version.py থেকে পড়া হয়; Gradle এর যে ছাঁচ, সেটা আসল ফাইলে মেলে কিনা
        self.assertRegex(_text(ROOT, "josna", "_version.py"), r'__version__\s*=\s*"(\d+)\.(\d+)\.(\d+)')
        self.assertNotRegex(build, r"(?i)(storePassword|keyPassword)\s+['\"]")

    def test_start_pages_are_in_the_website(self):
        site = os.path.join(ROOT, "website")
        if not os.path.isfile(os.path.join(site, "index.html")):
            self.skipTest("website/ ফোল্ডার নেই")
        for name in ("playground.html", "learn.html", "assets/editor.js"):
            self.assertTrue(os.path.isfile(os.path.join(site, name)), name)
        self.assertIn('id="code"', _text(site, "playground.html"))   # অ্যাপ এই ঘরে কোড বসায় আর পড়ে

    def test_workflow(self):
        flow = _text(ROOT, ".github", "workflows", "android.yml")
        uses = re.findall(r"uses:\s*(\S+)", flow)
        self.assertTrue(uses)
        for action in uses:
            self.assertRegex(action, r"@[0-9a-f]{40}$", action)
        self.assertIn("permissions:\n  contents: read", flow)
        self.assertIn("assembleDebug", flow)
        self.assertIn("secrets.JOSNA_KEYSTORE_B64", flow)


HARNESS = """
import dev.pages.josna.app.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public class Harness {
    public static void main(String[] args) throws Exception {
        Path dir = Paths.get(args[0]);
        String code = new String(Files.readAllBytes(dir.resolve("code.txt")), StandardCharsets.UTF_8);
        Files.write(dir.resolve("java-link.txt"), dev.pages.josna.app.Probe.link(code).getBytes(StandardCharsets.UTF_8));
        int n = 0;
        for (String payload : new String(Files.readAllBytes(dir.resolve("payloads.txt")), StandardCharsets.US_ASCII).split("\\n")) {
            String result;
            try {
                result = "ok " + Probe.decode(payload);
            } catch (IllegalArgumentException e) {
                result = "bad";
            }
            Files.write(dir.resolve("out" + n++ + ".txt"), result.getBytes(StandardCharsets.UTF_8));
        }
        for (String path : new String[] {"/", "/playground.html", "/a/../b", "/assets/", "/x\\\\y", "//a//b.js"}) {
            System.out.println(path + " " + Probe.asset(path));
        }
        System.out.println(Probe.cached("cdn.jsdelivr.net", "/npm/pyodide@0.26.4/full/pyodide.js"));
        System.out.println(Probe.cached("cdn.jsdelivr.net", "/npm/other@1/x.js"));
        System.out.println(Probe.cached("evil.example", "/pyodide/x.js"));
    }
}
"""
# Links প্যাকেজের ভিতরে গোপন (package-private), তাই একই প্যাকেজে ছোট একটা দরজা
PROBE = """
package dev.pages.josna.app;

public class Probe {
    public static String link(String code) { return Links.link(code); }
    public static String decode(String payload) { return Links.decode(payload); }
    public static String asset(String path) { return String.valueOf(Links.assetPath(path)); }
    public static boolean cached(String host, String path) { return Links.isCached("https", host, path); }
}
"""


@unittest.skipUnless(shutil.which("javac") and shutil.which("java"), "javac নেই")
class LinksJavaTest(unittest.TestCase):
    def test_java_and_python_links_match(self):
        rng = random.Random(3)
        code = 'দেখাও("নমস্কার 🌙")\n' * 50 + "".join(rng.choice("কখগঘ abc\n") for _ in range(5000))
        good = share.encode(code).split("#jn1=")[1]
        bomb = share.encode("a" * (3 * 1024 * 1024)).split("#jn1=")[1]
        with tempfile.TemporaryDirectory() as tmp:
            for name, text in (("code.txt", code), ("payloads.txt", "\n".join([good, bomb, good[:-9], "AAAA*", "A"])),
                               ("Harness.java", HARNESS), ("Probe.java", PROBE)):
                with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="") as fh:
                    fh.write(text)
            out = os.path.join(tmp, "out")
            subprocess.run(["javac", "-encoding", "utf-8", "-d", out, os.path.join(JAVA, "Links.java"),
                            os.path.join(tmp, "Probe.java"), os.path.join(tmp, "Harness.java")],
                           check=True, capture_output=True, timeout=120)
            done = subprocess.run(["java", "-cp", out, "Harness", tmp], capture_output=True, check=True, timeout=60)
            results = [_text(tmp, f"out{n}.txt") for n in range(5)]
            self.assertEqual(share.decode(_text(tmp, "java-link.txt")), code)
        self.assertEqual(results[0], "ok " + code)
        self.assertEqual(results[1:], ["bad"] * 4)
        self.assertEqual(done.stdout.decode().split(), [
            "/", "index.html", "/playground.html", "playground.html", "/a/../b", "null",
            "/assets/", "assets/index.html", "/x\\y", "null", "//a//b.js", "a/b.js", "true", "false", "false"])


if __name__ == "__main__":
    unittest.main()
