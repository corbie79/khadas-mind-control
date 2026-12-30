from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from mind_control import app, display, firmware, i18n
from mind_control.hardware import GPU, State


class DisplayTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.select_language, "ko")
        saved = patch.object(i18n, "saved_language", return_value="auto")
        saved.start()
        self.addCleanup(saved.stop)
        self.gpu = GPU("NVIDIA RTX", "0000:01:00.0", "nvidia", "D0", "on", "active", "Disabled")
        self.state = State(10, 2, 40, 90, "Full", True, "power", set(app.PROFILES), False, self.gpu)
        self.menu = app.Menu(kind="gpu")
        self.menu.open(self.state, False)
        self.data = {"temperature.gpu": "54", "utilization.gpu": "51"}
        self.menu.history.extend([
            (0, {"temperature.gpu": "55", "utilization.gpu": "0"}),
            (2, self.data),
        ])

    def render(self, sensors=None, pending=None):
        lines = []
        def write(y, x, text, style):
            self.assertLess(y, 22)
            self.assertLessEqual(x + display.width(text), 62)
            lines.append(text)

        win = SimpleNamespace(getmaxyx=lambda: (22, 64), erase=lambda: None,
                              refresh=lambda: None, addstr=write)
        with patch.object(display.c, "has_colors", return_value=False):
            display.draw(win, "CPU", self.state, "서비스 조회 불가", False, self.menu,
                         pending, "", sensors or (self.data, ""))
        return "\n".join(lines)

    def test_language_priority(self):
        with patch.dict("os.environ", {"LANG": "en_US.UTF-8"}, clear=True):
            i18n.select_language()
            self.assertEqual(i18n.tr("꺼짐"), "Off")
            with patch.dict("os.environ", {"MIND_LANG": "ko"}):
                i18n.select_language()
                self.assertEqual(i18n.tr("꺼짐"), "꺼짐")
                i18n.select_language("en")
                self.assertEqual(i18n.tr("꺼짐"), "Off")
            with patch.dict("os.environ", {"LC_ALL": "ko_KR.UTF-8"}):
                i18n.select_language()
                self.assertEqual(i18n.tr("꺼짐"), "꺼짐")

    def test_regional_locales(self):
        for locale, code in (("en", "en-US"), ("en_GB.UTF-8", "en-GB"),
                             ("ja_JP", "ja"), ("zh-Hant", "zh-TW"), ("zh_HK", "zh-TW"),
                             ("zh-Hans", "zh-CN"), ("zh_CN.UTF-8", "zh-CN"),
                             ("mn_MN", "mn"), ("fr_FR", "fr"), ("pt_BR", "pt-BR")):
            with self.subTest(locale=locale), patch.dict("os.environ", {"LANG": locale}, clear=True):
                i18n.select_language()
                self.assertEqual(i18n.current_language(), code)
        self.assertEqual(i18n.catalog("zh-CN")["펌웨어"], "固件")
        self.assertEqual(i18n.catalog("zh-TW")["펌웨어"], "韌體")
        self.assertEqual(i18n.catalog("en-GB")["취소했습니다."], "Cancelled.")
        self.assertEqual(i18n.catalog("en-US")["취소했습니다."], "Canceled.")

    def test_all_catalogs_and_views(self):
        for code in i18n.LANGUAGES:
            with self.subTest(code=code):
                i18n.select_language(code)
                if code != "ko":
                    self.assertEqual(i18n.catalog(code).keys(), i18n.EN.keys())
                for source in i18n.EN:
                    translation = i18n.tr(source)
                    self.assertTrue(translation.strip())
                    self.assertEqual(source.count("{}"), translation.count("{}"))
                self.menu = app.Menu(kind="language")
                self.menu.open_language()
                screen = self.render()
                self.assertIn(i18n.tr("자동 (시스템 언어)"), screen)
                self.assertIn(i18n.tr("● 현재 설정"), screen)
                for name in i18n.NAMES.values():
                    self.assertIn(name, screen)
                self.menu.language_index = None
                main = self.render()
                self.assertIn(i18n.tr("CPU 모드"), main)
                self.assertIn(i18n.tr("언어 설정"), main)
                self.assertIn(i18n.NAMES[code] + "   [L]", main)
                for index in (0, 1, 2, 3, 4):
                    action, _ = app.choose(index, self.state, False)
                    if action:
                        confirmation = self.render(pending=action)
                        self.assertIn(i18n.tr(action[2]), confirmation)
                        self.assertIn("DISCLAIMER.md", confirmation)
                self.menu.kind = "gpu"
                self.menu.open(self.state, False)
                self.assertIn(i18n.tr("GPU 온도"), self.render())
                self.menu.charts = False
                self.assertIn(i18n.tr("드라이버"), self.render())
                self.menu.update = firmware.UpdateMenu(firmware.Board("Khadas", "Mind", "K1014", "1.1", "", "1.2"))
                self.assertIn(i18n.tr("잘못된 펌웨어는 부팅 불능을 초래할 수 있습니다."), self.render())
                output = StringIO()
                with redirect_stdout(output), patch.object(display, "gpu_metrics", return_value=(self.data, "")):
                    display.snapshot("CPU", self.state, "꺼짐")
                if code != "ko":
                    self.assertNotRegex(output.getvalue(), "[가-힣]")

    def test_language_save_failure_message(self):
        self.menu = app.Menu(language_index=i18n.LANGUAGE_OPTIONS.index("ko"))
        with patch.object(app, "save_language", side_effect=PermissionError):
            self.menu.pick_language()
        self.assertIn("저장 실패 · 이번 실행에만 적용됩니다.", self.render())

    def test_charts_and_details(self):
        screen = self.render()
        self.assertIn("Δ -1 °C", screen)
        self.assertIn("Δ +51 %p", screen)
        self.assertIn("최저 0  최고 51", screen)
        self.assertIn("█", screen)
        i18n.select_language("en")
        self.assertIn("Δ +51 pp", self.render())
        self.menu.charts = False
        self.assertIn("GPU usage", self.render())
        self.assertNotRegex(self.render(), "[가-힣]")

    def test_elapsed_time_and_missing_data(self):
        history = [(0, {"a": "99"}), (56, {"a": "0"}), (60, {"a": "50"})]
        values = display.timeline(history, "a")
        self.assertEqual(values, [None] * 27 + [0, None, 50])
        lines = display.graph_rows(values, 30, 0, 100)
        self.assertEqual(lines[-1][-3:], "· █")
        self.menu.history.append((4, {}))
        screen = self.render(({}, "센서 값 조회 불가"))
        self.assertNotIn("Δ", screen)
        self.assertIn("GPU 사용률  —", screen)

    def test_english_confirmation_and_firmware(self):
        i18n.select_language("en")
        self.menu = app.Menu()
        action, _ = app.choose(2, self.state, False)
        self.assertIn("Set all CPUs to Performance mode?", self.render(pending=action))
        self.menu.update = firmware.UpdateMenu(firmware.Board("Khadas", "Mind", "K1014", "1.1", "", "1.2"))
        self.assertNotRegex(self.render(), "[가-힣]")

    def test_english_snapshot(self):
        i18n.select_language("en")
        output = StringIO()
        with redirect_stdout(output), patch.object(display, "gpu_metrics", return_value=(self.data, "")):
            display.snapshot("CPU", self.state, "꺼짐")
        self.assertIn("GPU temp", output.getvalue())
        self.assertIn("54 °C", output.getvalue())
        self.assertNotRegex(output.getvalue(), "[가-힣]")
