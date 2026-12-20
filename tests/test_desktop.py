"""Opt-in integration test with an actual package, a photograph and a disposable Sider."""
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch


class FirstSetup(unittest.TestCase):
    @unittest.skipUnless(os.environ.get("PES_TEST_DATA"), "Set PES_TEST_DATA to the PES Data folder")
    def test_data_folder_imports_both_collections(self):
        from faceapp import library
        from PIL import Image

        # Blender interprets braces in sandbox temp paths as render variables.
        with tempfile.TemporaryDirectory(dir=library.LIB.parent) as temp, patch.object(library, "LIB", Path(temp)):
            for batch in (1, 2):
                library.scan(Path(os.environ["PES_TEST_DATA"]), limit=1)
                rows = library.items()
                edits = [r for r in rows if "::" in r["source"]]
                players = {r["player"] for r in rows if "::" not in r["source"]}
                self.assertEqual(len(edits), batch)
                self.assertGreaterEqual(len(players - {"6259"}), batch)
                with Image.open(library.LIB / edits[0]["key"] / "thumbnail-rgb.png") as image:
                    red, green, blue = image.convert("RGB").getpixel((128, 128))
                    self.assertGreater(red - blue, 10)

    def test_running_window_sees_newly_installed_parsers(self):
        import importlib.util
        import sys
        from PySide6 import QtWidgets as W
        from faceapp import ui

        app = W.QApplication.instance() or W.QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            tools = root / "tools" / "python"
            with patch.object(ui, "CONFIG", root / "settings.json"), \
                 patch.object(sys, "path", [str(tools), *sys.path]):
                window = ui.Window(first_launch=False)
                self.addCleanup(window.close)
                self.assertIsNone(importlib.util.find_spec("new_setup_parser"))
                tools.mkdir(parents=True)
                parser = tools / "new_setup_parser.py"
                parser.touch()
                window.action = "setup"
                window.pending_config = {}
                window.complete({"count": 8, "added": 8})
                self.assertEqual(importlib.util.find_spec("new_setup_parser").origin, str(parser))
                self.assertIn("8 added", window.status.text())


@unittest.skipUnless(os.environ.get("PES_TEST_PHOTO"),"Set PES_TEST_PHOTO to a local test portrait")
class DesktopFlow(unittest.TestCase):
    def test_generate_install_compare_and_restore(self):
        from PySide6 import QtWidgets as W, QtTest as T
        from faceapp.ui import Window,STYLE
        from faceapp.native import REAL,validate
        from faceapp.library import items
        if not items():
            self.skipTest("Complete native template setup first")
        app = W.QApplication.instance() or W.QApplication([])
        app.setStyleSheet(STYLE)
        window = Window(first_launch=False)
        def wait():
            end = time.monotonic()+240
            while window.proc and time.monotonic()<end:
                T.QTest.qWait(150)
            self.assertIsNone(window.proc,"Desktop worker timeout")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"sider.ini").write_bytes(b"[sider]\r\nlivecpk.enabled = 1\r\n")
            window.config = dict(ready=True,game="",sider=temp,export=str(root/"exports"))
            window.show()
            T.QTest.qWait(300)
            window.photos.dropped.emit([os.environ["PES_TEST_PHOTO"]])
            T.QTest.keyClicks(window.pid,"987654325")
            window.res.setCurrentText("1024")
            window.geninstall.click()
            wait()
            self.assertTrue(window.last,window.logs.toPlainText())
            self.assertTrue(window.last["installed"])
            validate(root/"livecpk/AI-Faces"/REAL/"987654325")
            self.assertEqual(window.stack.currentWidget(),window.orbit,window.logs.toPlainText())
            window.compare.click()
            self.assertEqual(window.stack.currentWidget(),window.source_img)
            window.compare.click()
            if os.environ.get("PES_TEST_SCREENSHOT"):
                T.QTest.qWait(200)
                window.grab().save(os.environ["PES_TEST_SCREENSHOT"])
            self.assertTrue(window.orbit.parts)
            window.restore()
            wait()
            self.assertFalse((root/"livecpk/AI-Faces"/REAL/"987654325").exists())
            window.close()

