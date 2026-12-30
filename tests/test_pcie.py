import curses
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from mind_control import app, display, hardware, i18n, pcie


class PcieTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.addCleanup(i18n.select_language, "ko")
        self.root = Path(temp.name)
        self.bridge = self.root / "devices/0000:00:06.0"
        self.device = self.bridge / "0000:01:00.0"
        self.devices = self.root / "bus/pci/devices"
        self.devices.mkdir(parents=True)
        self.attrs = self.device / "link"
        self.attrs.mkdir(parents=True)
        (self.devices / self.device.name).symlink_to(self.device, target_is_directory=True)
        (self.device / "vendor").write_text("0x10de")
        (self.device / "class").write_text("0x030000")
        (self.device / "device").write_text("0x2d04")
        (self.device / "d3cold_allowed").write_text("0")
        (self.bridge / "class").write_text("0x060400")
        (self.bridge / "aer_dev_correctable").write_text("RxErr 11\nBadTLP 6\nTOTAL_ERR_COR 15\n")
        (self.bridge / "aer_dev_fatal").write_text("TOTAL_ERR_FATAL 0\n")
        self.l1 = self.attrs / "l1_aspm"
        self.l1.write_text("1")
        self.monitor = hardware.Monitor(self.root, self.root)
        devices = patch.object(pcie, "DEVICES", self.devices)
        devices.start()
        self.addCleanup(devices.stop)
        self.link = self.monitor.sample().gpu.pcie

    def test_status_and_aer(self):
        self.assertEqual(self.link.address, self.device.name)
        self.assertEqual(self.link.port, self.bridge.name)
        self.assertTrue(self.link.states["L1"])
        self.assertFalse(self.link.d3cold)
        self.assertIsNone(self.link.states["L1.1"])
        self.assertEqual(self.link.writable, {"L1"})
        self.assertEqual(self.link.errors, {"TOTAL_ERR_COR": 15, "RxErr": 11, "BadTLP": 6, "TOTAL_ERR_FATAL": 0})
        rows = dict(display.pcie_values(self.link))
        self.assertEqual(rows["ASPM L1.2"], "조회 불가")
        self.assertEqual(rows["AER 비치명적"], "—")

    @patch.object(pcie.subprocess, "run")
    def test_toggle_and_verify(self, run):
        def write_mock(args, **kwargs):
            if args[-1] == "-v":
                return
            self.assertEqual(args, ["/usr/bin/sudo", "-n", "/usr/bin/tee", "--",
                                    str(self.devices / self.device.name / "link/l1_aspm")])
            self.l1.write_text(kwargs["input"])
        run.side_effect = write_mock
        for value in (False, True):
            link = self.monitor.sample().gpu.pcie
            self.assertEqual(pcie.change(link, "L1", value), "ASPM 설정을 확인했습니다.")
            self.assertEqual(self.l1.read_text(), str(int(value)) + "\n")
        run.side_effect = None
        self.assertIn("다릅니다", pcie.change(self.link, "L1", False))

    @patch.object(pcie.subprocess, "run")
    def test_refuse_unavailable_or_changed_targets(self, run):
        for label in ("L1.2", "../power/control", "clkpm"):
            self.assertIn("변경할 수 없는", pcie.change(self.link, label, True))
        self.l1.chmod(0o444)
        self.assertIn("바뀌었습니다", pcie.change(self.link, "L1", False))
        self.l1.chmod(0o644)
        self.l1.write_text("0")
        (self.attrs / "l1_1_aspm").write_text("0")
        self.assertIn("먼저", pcie.blocked(self.monitor.sample().gpu.pcie, "L1.1"))
        self.assertIn("바뀌었습니다", pcie.change(self.link, "L1", False))
        (self.device / "vendor").write_text("0x8086")
        self.assertIsNone(pcie.inspect_link(self.device))
        run.assert_not_called()

    @patch.object(pcie.subprocess, "run")
    def test_unplug_during_authentication(self, run):
        run.side_effect = lambda *a, **k: (self.devices / self.device.name).unlink()
        self.assertIn("바뀌었습니다", pcie.change(self.link, "L1", False))
        run.assert_called_once_with(["/usr/bin/sudo", "-v"], check=True)

    def test_menu_approval(self):
        def press(keys):
            win = MagicMock()
            win.getmaxyx.return_value = (22, 64)
            win.getch.side_effect = [ord(k) if isinstance(k, str) else k for k in keys] + [ord("q")]
            with (patch.object(app, "c") as terminal, patch.object(app, "display"),
                  patch.object(app.guard, "status", return_value=("꺼짐", False)),
                  patch.object(pcie, "change", return_value="ASPM 설정을 확인했습니다.") as change,
                  patch.object(app.subprocess, "run") as command):
                terminal.KEY_DOWN = curses.KEY_DOWN
                app.run(win, self.monitor)
                command.assert_not_called()
            return change

        for keys in ("aY", "a\n", "a\n\x1bY", "a\nnY", "a\n\nY", ["a", curses.KEY_DOWN, "\n", "Y"]):
            with self.subTest(keys=keys):
                press(keys).assert_not_called()
        press("ar\nY").assert_called_once_with(self.link, "L1", False)
        self.l1.write_text("0")
        press([curses.KEY_DOWN] * 4 + ["\n", "\n", "Y"]).assert_called_once_with(
            self.monitor.sample().gpu.pcie, "L1", True)

    def test_localized_screen_and_delta(self):
        menu = app.Menu(kind="aspm")
        menu.open(self.monitor.sample(), False)
        (self.bridge / "aer_dev_correctable").write_text("TOTAL_ERR_COR 20\n")
        state = self.monitor.sample()
        for language in i18n.LANGUAGES:
            with self.subTest(language=language), patch.object(display.c, "has_colors", return_value=False):
                i18n.select_language(language)
                win = MagicMock()
                win.getmaxyx.return_value = (22, 64)
                display.draw(win, "CPU", state, "", False, menu, None, "")
                text = [call.args[2] for call in win.addstr.call_args_list]
                self.assertIn("+5", text)
                self.assertIn(i18n.tr("↑↓ 이동   Enter 전환   R 기준 갱신   Esc 돌아가기"), text)
                self.assertIn(i18n.tr("L1을 끄면 L1.1과 L1.2도 꺼집니다."), text)
