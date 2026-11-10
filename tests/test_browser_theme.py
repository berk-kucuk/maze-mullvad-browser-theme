"""maze-mullvad-browser-theme tests. No root needed.

The apply and restore scripts run against fake icon trees in a temp dir (their
paths are taken from MBT_* environment variables). The stylesheets are checked
for the scoping that keeps web content untouched, and, when Mullvad Browser is
installed, against the browser's own pages and design tokens, so a release that
renames them shows up at build time.
"""
from __future__ import annotations

import os
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
SYSTEM = ROOT / "system"
STYLESHEETS = ("maze-chrome.css", "maze-logo.css")
BROWSER = pathlib.Path("/opt/mullvad-browser")
SIZES = (16, 32, 48, 64, 128)


def top_level_blocks(css: str) -> list[str]:
    """Returns the prelude of every top-level block, comments removed."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    preludes, depth, start = [], 0, 0
    for i, ch in enumerate(css):
        if ch == "{":
            if depth == 0:
                preludes.append(css[start:i].strip())
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                raise AssertionError("unbalanced }")
            if depth == 0:
                start = i + 1
    if depth != 0:
        raise AssertionError("unbalanced {")
    return preludes


class StylesheetTestCase(unittest.TestCase):
    def test_every_rule_is_scoped_to_the_browsers_own_pages(self):
        for name in STYLESHEETS:
            for prelude in top_level_blocks((SYSTEM / name).read_text()):
                with self.subTest(sheet=name, block=prelude[:60]):
                    self.assertTrue(prelude.startswith("@-moz-document"), prelude)
                    urls = re.findall(r'url(?:-prefix)?\("([^"]+)"\)', prelude)
                    self.assertTrue(urls)
                    for url in urls:
                        self.assertRegex(url, r"^(chrome://|about:)")

    def test_logo_lives_only_in_the_logo_sheet(self):
        self.assertNotIn("@MAZE_LOGO@", (SYSTEM / "maze-chrome.css").read_text())
        self.assertNotIn("heading-logo", (SYSTEM / "maze-chrome.css").read_text())
        self.assertIn("@MAZE_LOGO@", (SYSTEM / "maze-logo.css").read_text())

    def test_logo_has_no_mullvad_navy_left(self):
        svg = (SYSTEM / "maze-logo.svg").read_text().upper()
        for navy in ("#205C9D", "#05101B"):
            self.assertNotIn(navy, svg)

    def test_autoconfig_file_starts_with_a_comment(self):
        # Firefox skips the first line of an autoconfig file.
        self.assertTrue((SYSTEM / "maze-theme.cfg").read_text().startswith("//"))
        self.assertIn('"maze-theme.cfg"', (SYSTEM / "maze-theme.js").read_text())


class ApplyRestoreTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)
        share = self.tmp / "share"
        (share / "appicon").mkdir(parents=True)
        self.browser = self.tmp / "browser"
        self.hicolor = self.tmp / "hicolor"
        for size in SIZES:
            (share / "appicon" / f"{size}.png").write_bytes(b"maze %d" % size)
            self.menu_icon(size).parent.mkdir(parents=True, exist_ok=True)
            self.menu_icon(size).write_bytes(b"mullvad menu %d" % size)
            self.window_icon(size).parent.mkdir(parents=True, exist_ok=True)
            self.window_icon(size).write_bytes(b"mullvad window %d" % size)
        self.state = self.tmp / "state"
        self.conf = self.tmp / "conf"
        self.env = dict(os.environ, MBT_LIB=str(SYSTEM), MBT_SHARE=str(share),
                        MBT_STATE=str(self.state), MBT_BROWSER=str(self.browser),
                        MBT_HICOLOR=str(self.hicolor), MBT_CONF=str(self.conf))

    def menu_icon(self, size):
        return self.hicolor / f"{size}x{size}" / "apps" / "mullvad-browser.png"

    def window_icon(self, size):
        return self.browser / "browser" / "chrome" / "icons" / "default" / f"default{size}.png"

    def run_script(self, name):
        r = subprocess.run(["bash", str(SYSTEM / name)], env=self.env, check=False,
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def assert_stock(self):
        for size in SIZES:
            self.assertEqual(self.menu_icon(size).read_bytes(), b"mullvad menu %d" % size)
            self.assertEqual(self.window_icon(size).read_bytes(), b"mullvad window %d" % size)

    def test_apply_replaces_icons_and_turns_the_logo_sheet_on(self):
        self.run_script("apply")
        for size in SIZES:
            self.assertEqual(self.menu_icon(size).read_bytes(), b"maze %d" % size)
            self.assertEqual(self.window_icon(size).read_bytes(), b"maze %d" % size)
        self.assertTrue((self.state / "logo-on").exists())

    def test_apply_twice_then_restore_gives_back_mullvads_icons(self):
        self.run_script("apply")
        # A second apply (package reinstall) must not back up our own icons.
        self.run_script("apply")
        self.run_script("restore")
        self.assert_stock()
        self.assertFalse((self.state / "logo-on").exists())

    def test_browser_upgrade_is_backed_up_fresh(self):
        self.run_script("apply")
        self.menu_icon(32).write_bytes(b"mullvad menu v2")
        self.run_script("apply")  # what the pacman hook does after the upgrade
        self.assertEqual(self.menu_icon(32).read_bytes(), b"maze 32")
        self.run_script("restore")
        self.assertEqual(self.menu_icon(32).read_bytes(), b"mullvad menu v2")

    def test_restore_leaves_unthemed_icons_alone(self):
        self.run_script("apply")
        self.window_icon(64).write_bytes(b"mullvad window v3")
        self.run_script("restore")
        self.assertEqual(self.window_icon(64).read_bytes(), b"mullvad window v3")

    def test_logo_can_be_turned_off(self):
        self.run_script("apply")
        self.conf.write_text("LOGO=0\n")
        self.run_script("apply")
        self.assert_stock()
        self.assertFalse((self.state / "logo-on").exists())

    def test_missing_browser_is_skipped(self):
        shutil.rmtree(self.browser)
        self.run_script("apply")
        self.assertFalse((self.state / "logo-on").exists())


@unittest.skipUnless((BROWSER / "browser" / "omni.ja").exists(), "Mullvad Browser not installed")
class InstalledBrowserTestCase(unittest.TestCase):
    """The theme must fit the Mullvad Browser it is built against."""

    @classmethod
    def setUpClass(cls):
        cls.files = {}
        for omni in (BROWSER / "browser" / "omni.ja", BROWSER / "omni.ja"):
            with zipfile.ZipFile(omni) as z:
                for name in z.namelist():
                    if name.endswith((".css", ".html", ".xhtml", ".mjs", ".js")):
                        cls.files[name] = z.read(name).decode("utf-8", "replace")
        cls.all_css = "\n".join(t for n, t in cls.files.items() if n.endswith(".css"))

    def page(self, suffix):
        return next(t for n, t in self.files.items() if n.endswith(suffix))

    def test_design_tokens_still_exist(self):
        for token in ("--toolbox-background-color", "--toolbar-background-color",
                      "--toolbar-field-background-color", "--tab-background-color-selected",
                      "--panel-background-color", "--background-color-canvas",
                      "--button-background-color-primary", "--button-text-color-primary",
                      "--message-bar-background-color", "--urlbar-box-background-color",
                      "--about-dialog-background-color"):
            with self.subTest(token=token):
                self.assertIn(token + ":", self.all_css)

    def test_start_page_still_has_the_themed_elements(self):
        html = self.page("mullvad-browser/aboutMullvadBrowser.html")
        for element in ('id="header"', 'id="heading-container"', 'id="heading-logo"', 'id="footer"'):
            self.assertIn(element, html)

    def test_about_dialog_still_has_the_themed_elements(self):
        xhtml = self.page("browser/aboutDialog.xhtml")
        for element in ('id="leftBox"', 'id="detailsBox"'):
            self.assertIn(element, xhtml)

    def test_window_icons_have_the_sizes_apply_replaces(self):
        for size in SIZES:
            self.assertTrue((BROWSER / "browser/chrome/icons/default" / f"default{size}.png").exists())

    def test_built_in_dark_theme_still_ships(self):
        self.assertIn("firefox-compact-dark@mozilla.org", self.page("modules/BuiltInThemeConfig.sys.mjs"))


if __name__ == "__main__":
    unittest.main()
