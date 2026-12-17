import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "jarvis-installer")]

import build_release
import package_for_windows

try:
    import install_gui
except ImportError:  # Python without tkinter
    install_gui = None


class Release(unittest.TestCase):
    def test_every_program_file_is_packed_and_nothing_private(self):
        self.assertEqual(sorted(p.name for p in ROOT.glob("jarvis*.py")), sorted(build_release.PYTHON_FILES))
        with tempfile.TemporaryDirectory() as folder:
            web = Path(folder, "web")
            (web / "dist").mkdir(parents=True)
            (web / "dist" / "index.html").write_text("x")
            (web / "server.mjs").write_text("x")
            (web / ".env").write_text("SECRET")
            target = Path(folder, "Jarvis")
            with mock.patch.object(build_release, "WEB", web):
                build_release.stage(target)
            names = {p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file()}
        expected = {*build_release.FILES, *build_release.INSTALLER_FILES,
                    "jarvis-web/server.mjs", "jarvis-web/dist/index.html"}
        self.assertEqual(names, expected)
        self.assertFalse([n for n in names if "config" in n or ".env" in n])

    def test_windows_package_does_not_copy_settings(self):
        source = Path(package_for_windows.__file__).read_text(encoding="utf-8")
        self.assertNotIn("jarvis_config", source)
        self.assertRegex(package_for_windows.PYTHON_SHA256, r"^[0-9a-f]{64}$")

    def test_versions_match(self):
        version = build_release.VERSION
        for name in ("jarvis-installer/install-windows.ps1", "jarvis-installer/install.sh",
                     "jarvis_lightweight_installer/jarvis_setup.iss", "jarvis-web/package.json"):
            self.assertIn(version, (ROOT / name).read_text(encoding="utf-8"), name)


class Installers(unittest.TestCase):
    def test_no_dangerous_old_habits(self):
        script = (ROOT / "jarvis-installer/install-windows.ps1").read_text(encoding="utf-8")
        self.assertTrue(script.isascii())  # PowerShell 5.1 reads other letters wrongly
        self.assertNotIn("setx", script)
        self.assertNotIn("HKLM", script)
        shell = (ROOT / "jarvis-installer/install.sh").read_text(encoding="utf-8")
        self.assertNotRegex(shell, r"\$\{\w+\^\^\}|grep -\w*P")  # not on macOS

    def test_git_keeps_the_right_line_ends(self):
        result = subprocess.run(["git", "check-attr", "eol", "jarvis-installer/install.sh",
                                 "jarvis-installer/install-windows.bat"],
                                cwd=ROOT, capture_output=True, text=True, check=False)
        if result.returncode:
            self.skipTest("not a git checkout")
        self.assertEqual(re.findall(r"eol: (\w+)", result.stdout), ["lf", "crlf"])

    @unittest.skipUnless(install_gui, "tkinter is not installed")
    def test_window_helpers(self):
        names = [name for name, _, _ in install_gui.read_models()]
        self.assertEqual(names[0], "qwen2.5-coder:1.5b")
        self.assertEqual(install_gui.split_custom("mistral:7b, hf.co/a/b:Q4 x;calc -bad"),
                         (["mistral:7b", "hf.co/a/b:Q4"], ["x;calc", "-bad"]))
        self.assertIn("a b", install_gui.install_command(["a", "b"]))
        self.assertIn("none", install_gui.install_command([]))
        self.assertEqual(install_gui.clean_line("\x1b[1Gpulling 10%\rpulling 20%\n"), "pulling 20%")


if __name__ == "__main__":
    unittest.main()
