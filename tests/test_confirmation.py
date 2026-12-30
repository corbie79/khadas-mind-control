import curses
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from mind_control import app, i18n


class ConfirmationTest(unittest.TestCase):
    def setUp(self):
        config = TemporaryDirectory()
        self.addCleanup(config.cleanup)
        env = patch.dict("os.environ", {"XDG_CONFIG_HOME": config.name, "MIND_LANG": ""})
        env.start()
        self.addCleanup(env.stop)
        i18n.select_language("ko")
        self.addCleanup(i18n.select_language, "ko")

    def run_keys(self, keys):
        win = MagicMock()
        win.getmaxyx.return_value = (24, 80)
        win.getch.side_effect = [ord(key) if isinstance(key, str) else key for key in keys] + [ord("q")]
        monitor = MagicMock()
        monitor.sample.return_value.gpu = None
        monitor.sample.return_value.turbo = True
        monitor.sample.return_value.available = set(app.PROFILES)
        monitor.sample.return_value.epp = "balance_performance"
        with (patch.object(app, "c") as terminal, patch.object(app, "display"),
              patch.object(app.guard, "status", return_value=("꺼짐", False)),
              patch.object(app.guard, "change") as change,
              patch.object(app.subprocess, "run") as command):
            for name in ("KEY_UP", "KEY_DOWN", "KEY_LEFT", "KEY_RIGHT", "KEY_ENTER", "KEY_RESIZE"):
                setattr(terminal, name, getattr(curses, name))
            app.run(win, monitor)
        return change, command

    def test_no_implicit_approval(self):
        for keys in ("y", "s", "sN", "t\x1b", "s\n", "t\r", "snY"):
            with self.subTest(keys=keys):
                change, command = self.run_keys(keys)
                change.assert_not_called()
                command.assert_not_called()

    def test_language_picker(self):
        change, command = self.run_keys(["L", curses.KEY_DOWN, "Y", "s", "\x1b"])
        self.assertEqual(i18n.current_language(), "ko")
        self.assertFalse(i18n.preference_path().exists())
        change.assert_not_called()
        command.assert_not_called()
        change, command = self.run_keys(["g", "L", curses.KEY_DOWN, "\n", "\t", "\x1b"])
        self.assertEqual(i18n.current_language(), "en-US")
        self.assertEqual(i18n.saved_language(), "en-US")
        change.assert_not_called()
        command.assert_not_called()

    def test_language_row_saves_only_on_enter(self):
        up, down = curses.KEY_UP, curses.KEY_DOWN
        change, command = self.run_keys([up, "\n", down, "\n", "\n", down, "\x1b"])
        change.assert_not_called()
        command.assert_not_called()
        self.assertEqual(i18n.current_language(), "en-US")
        with patch.dict("os.environ", {"LC_ALL": "fr_FR.UTF-8"}):
            i18n.select_language()
            self.assertEqual(i18n.current_language(), "en-US")
            self.run_keys([up, curses.KEY_RIGHT, up, up, "\n"])
            self.assertEqual(i18n.language_choice(), "auto")
            self.assertEqual(i18n.current_language(), "fr")
            self.assertEqual(i18n.preference_path().read_text().strip(), "auto")

    def test_startup_overrides_preserve_saved_language(self):
        i18n.save_language("ja")
        with patch.dict("os.environ", {"MIND_LANG": "zh_TW"}):
            i18n.select_language()
            self.assertEqual(i18n.current_language(), "zh-TW")
            i18n.select_language("mn")
            self.assertEqual(i18n.current_language(), "mn")
        self.assertEqual(i18n.saved_language(), "ja")
        i18n.preference_path().write_bytes(b"\xff")
        self.assertEqual(i18n.saved_language(), "auto")
        i18n.preference_path().write_text("unknown")
        self.assertEqual(i18n.saved_language(), "auto")

    def test_failed_save_preserves_previous_preference(self):
        i18n.save_language("ja")
        with patch.object(i18n.os, "replace", side_effect=PermissionError):
            self.run_keys(["L", curses.KEY_DOWN, "\n", "\x1b"])
        self.assertEqual(i18n.current_language(), "en-US")
        self.assertEqual(i18n.saved_language(), "ja")
        path = i18n.preference_path()
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_service_approval(self):
        change, command = self.run_keys("sY")
        change.assert_called_once_with(True)
        command.assert_not_called()

    def test_turbo_approval(self):
        change, command = self.run_keys("ty")
        change.assert_not_called()
        command.assert_called_once_with(app.command_for("turbo", False), check=True)

    def test_navigate_then_select(self):
        down, up = curses.KEY_DOWN, curses.KEY_UP
        for keys, action in (
            (["\n", up, "\n", "Y"], ("epp", "power")),
            (["\n", down, "\n", "Y"], ("epp", "performance")),
            ([down, "\n", up, "\n", "Y"], ("turbo", False)),
        ):
            with self.subTest(action=action):
                change, command = self.run_keys(keys)
                change.assert_not_called()
                command.assert_called_once_with(app.command_for(*action), check=True)
        change, command = self.run_keys([down, down, "\n", down, "\n", "Y"])
        change.assert_called_once_with(True)
        command.assert_not_called()

    def test_browsing_is_read_only(self):
        down, up = curses.KEY_DOWN, curses.KEY_UP
        for keys in (
            ["\n", "\n", "Y"],  # Current mode
            ["\n", up, "\x1b", "Y"],
            [down, "\n", down, "Y"],
            [down, down, "\n", down, "\n", "n", "Y"],
            [up, "\n", "s", "Y", "\x1b"],
            ["g", "s", "Y", "\x1b"],
        ):
            with self.subTest(keys=keys):
                change, command = self.run_keys(keys)
                change.assert_not_called()
                command.assert_not_called()

    def test_usb_copy_requires_confirmation(self):
        fw = app.firmware
        board = fw.Board("Khadas", "Mind", "Mind-K1014-PCB", "1.1", "", "1.2")
        release = fw.Release("bios", "1.3", "mind-bios-v1.3-261001.zip")
        with (patch.object(fw, "detect", return_value=board),
              patch.object(fw, "latest", return_value=release),
              patch.object(fw, "usb_target") as drive,
              patch.object(fw, "prepare") as prepare):
            for keys in ("fY", "f\n", "f\nnY", "f\n\x1bY", "f\n\nY"):
                self.run_keys(keys)
                prepare.assert_not_called()
            self.run_keys("f\nY")
            prepare.assert_called_once_with(release, drive.return_value)
