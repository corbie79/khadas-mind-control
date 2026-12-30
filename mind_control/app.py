import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor
import curses as c
from dataclasses import dataclass, field
import locale
import subprocess
import sys
import time

from . import display, firmware, guard, pcie
from .hardware import Monitor, PROFILES, command_for, gpu_metrics
from .i18n import LANGUAGE_OPTIONS, language_choice, normalize, save_language, select_language, tr

CONTROLS = ("epp", "turbo", "guard", "gpu", "aspm", "firmware", "language")
SHORTCUTS = ("epp", "epp", "epp", "turbo", "guard")
PAGES = {"g": "gpu", "f": "firmware", "a": "aspm"}


@dataclass
class Menu:
    kind: str = "epp"
    option: str | bool | None = None
    details: bool = False
    charts: bool = True
    language_index: int | None = None
    language_error: bool = False
    history: deque = field(default_factory=lambda: deque(maxlen=30))
    update: firmware.UpdateMenu | None = None
    aspm: str | None = None
    baseline: pcie.Link | None = None

    def options(self, s, enabled):
        if self.kind == "epp":
            return {k: name for k, name in PROFILES.items() if k in s.available}, s.epp
        current = s.turbo if self.kind == "turbo" else enabled
        return ({False: "끄기", True: "켜기"} if current is not None else {}), current

    def move(self, step, s, enabled):
        if self.option is None:
            self.kind = CONTROLS[(CONTROLS.index(self.kind) + step) % len(CONTROLS)]
        else:
            values = list(self.options(s, enabled)[0])
            self.option = values[(values.index(self.option) + step) % len(values)]

    def open(self, s, enabled):
        if self.kind == "language":
            self.open_language()
            return ""
        if self.kind == "aspm":
            self.baseline = s.gpu.pcie if s.gpu else None
            if not self.baseline:
                return "NVIDIA 장치 미감지"
            self.aspm = "L1"
            return ""
        if self.kind == "firmware":
            self.update = firmware.UpdateMenu(firmware.detect())
            return ""
        if self.kind == "gpu":
            self.details = True
            self.charts = True
            return ""
        choices, current = self.options(s, enabled)
        if not choices:
            return "사용 가능한 옵션이 없습니다. 장치 상태를 확인하세요."
        self.option = current if current in choices else next(iter(choices))
        return ""

    def open_language(self):
        self.language_index = LANGUAGE_OPTIONS.index(language_choice())
        self.language_error = False

    def pick_language(self):
        code = LANGUAGE_OPTIONS[self.language_index]
        select_language(code)
        try:
            save_language(code)
        except (OSError, RuntimeError):
            self.language_error = True
        else:
            self.language_index = None


def choose(index, s, enabled):
    """Resolve a 1–3, T or S shortcut to an explicit target."""
    kind = SHORTCUTS[index]
    if kind == "epp":
        value = list(PROFILES)[index]
    else:
        value = not (s.turbo if kind == "turbo" else enabled)
    return propose(kind, value, s, enabled)


def propose(kind, value, s, enabled):
    if kind == "epp":
        if value not in s.available:
            return None, "이 CPU에서 사용할 수 없는 모드입니다."
        if value == s.epp:
            return None, "이미 선택한 모드입니다."
        return ("epp", value, f"전체 CPU를 {PROFILES[value]} 모드로 변경할까요?"), ""
    if kind == "turbo":
        if s.turbo is None:
            return None, "터보 부스트 상태를 읽을 수 없습니다."
        if value == s.turbo:
            return None, "이미 적용된 설정입니다."
        return ("turbo", value, "터보 부스트를 " + ("켤까요?" if value else "끌까요?")), ""
    if kind != "guard":
        return None, "변경할 수 없는 항목입니다."
    if enabled is None:
        return None, "서비스 상태를 확인할 수 없어 변경하지 않았습니다."
    if value == enabled:
        return None, "이미 적용된 설정입니다."
    prompt = "외부 전원 절전 방지 서비스를 설치하고 자동 시작할까요?" if value else "절전 방지 서비스를 중지하고 자동 시작을 끌까요?"
    return ("guard", value, prompt), ""


def apply(action, monitor):
    kind, value, _ = action
    c.def_prog_mode()
    c.endwin()
    try:
        print(tr("관리자 권한이 필요합니다. 인증 요청이 뜨면 터미널에서 입력하세요."), flush=True)
        if kind == "guard":
            guard.change(value)
            return "서비스 명령 완료 · 위에서 실제 잠금 상태를 확인하세요."
        if kind == "aspm":
            return pcie.change(*value)
        subprocess.run(command_for(kind, value), check=True)
        if getattr(monitor.sample(), kind) != value:
            return "요청과 실제 설정이 다릅니다. 현재 값을 확인하세요."
        return "CPU 설정을 적용했습니다."
    except (OSError, RuntimeError, subprocess.CalledProcessError, KeyboardInterrupt) as error:
        print(tr("변경 실패 또는 취소"), tr(str(error)))
        try:
            input(tr("Enter 키로 돌아갑니다."))
        except (KeyboardInterrupt, EOFError):
            pass
        return "변경이 완료되지 않았습니다. 현재 상태를 확인하세요."
    finally:
        c.reset_prog_mode()
        c.flushinp()


def run(win, monitor):
    with ThreadPoolExecutor(max_workers=1) as pool:
        dashboard(win, monitor, pool)


def dashboard(win, monitor, pool):
    try:
        c.curs_set(0)
    except c.error:
        pass
    display.palette()
    c.set_escdelay(50)
    win.timeout(200)
    pending, message = None, ""
    menu = Menu()
    next_sample = next_guard = 0
    next_gpu = 0
    query = sensors = address = None
    shortcuts = [ord(ch) for ch in "123ts"]
    while True:
        now = time.monotonic()
        if now >= next_sample:
            s = monitor.sample()
            next_sample = now + 1
        if now >= next_guard:
            label, enabled = guard.status()
            next_guard = now + 3
        if menu.aspm:
            link = s.gpu.pcie if s.gpu else None
            if not link or (menu.baseline and link.identity != menu.baseline.identity):
                menu.aspm = menu.baseline = pending = None
                message = "설정 상태가 바뀌었습니다. 다시 선택하세요."
            elif menu.baseline is None:
                menu.baseline = link
            elif pending and link.states != pending[1][0].states:
                pending, message = None, "설정 상태가 바뀌었습니다. 다시 선택하세요."
        if menu.option is not None and menu.option not in menu.options(s, enabled)[0]:
            menu.option, message = None, "설정 상태가 바뀌었습니다. 다시 선택하세요."
        if not menu.details or not s.gpu or not s.gpu.awake:
            if query:
                query.cancel()
            query = sensors = address = None
            menu.history.clear()
            next_gpu = 0
            if menu.details and s.gpu:
                sensors = gpu_metrics(s.gpu)
        else:
            if address != s.gpu.address:
                address, sensors, query = s.gpu.address, None, None
                menu.history.clear()
                next_gpu = 0
            if query and query.done():
                sensors, query = query.result(), None
                menu.history.append((started, sensors[0]))
            if not query and now >= next_gpu:
                started = now
                next_gpu = now + 2
                query = pool.submit(gpu_metrics, s.gpu)
        display.draw(win, monitor.model, s, label, enabled, menu, pending, message, sensors)
        key = win.getch()
        if key in (ord("q"), ord("Q")):
            break
        if key in (-1, c.KEY_RESIZE):
            continue
        height, width = win.getmaxyx()
        if height < 22 or width < 64:
            pending = None
            if menu.update:
                menu.update.reset()
            continue
        enter = key in (10, 13, c.KEY_ENTER)
        if menu.language_index is not None:
            if enter:
                menu.pick_language()
            elif key in (27, c.KEY_LEFT, ord("l"), ord("L")):
                menu.language_index = None
            elif key in (c.KEY_UP, c.KEY_DOWN):
                step = 1 if key == c.KEY_DOWN else -1
                menu.language_index = (menu.language_index + step) % len(LANGUAGE_OPTIONS)
                menu.language_error = False
            continue
        if key in (ord("l"), ord("L")):
            menu.open_language()
            continue
        if menu.update:
            update = menu.update
            if update.drive and (enter or key in (27, c.KEY_LEFT, ord("N"), ord("n"))):
                update.reset()
            elif key in (27, c.KEY_LEFT):
                menu.update = None
            elif key in (c.KEY_UP, c.KEY_DOWN):
                update.reset()
                update.kind = "ec" if update.kind == "bios" else "bios"
            elif enter or (update.drive and key in (ord("y"), ord("Y"))):
                update.message = "USB 준비 중…" if update.drive else "Khadas 공식 버전 조회 중…"
                display.draw(win, monitor.model, s, label, enabled, menu, None, "")
                if update.drive:
                    update.confirm()
                else:
                    update.check()
                c.flushinp()
            continue
        if pending:
            if key in (ord("y"), ord("Y")):
                message = apply(pending, monitor)
                if menu.aspm and message == pcie.VERIFIED:
                    menu.baseline = None
                pending = None
                next_sample = next_guard = 0
                win.clear()
            elif enter or key in (27, c.KEY_LEFT, ord("n"), ord("N")):
                pending, message = None, "취소했습니다."
            continue
        message = ""
        if menu.aspm:
            if key in (27, c.KEY_LEFT):
                menu.aspm = menu.baseline = None
            elif key in (c.KEY_UP, c.KEY_DOWN):
                modes = list(pcie.ATTRS)
                step = 1 if key == c.KEY_DOWN else -1
                menu.aspm = modes[(modes.index(menu.aspm) + step) % len(modes)]
            elif key in (ord("r"), ord("R")):
                menu.baseline = link
            elif enter:
                message = pcie.blocked(link, menu.aspm)
                if not message:
                    target = not link.states[menu.aspm]
                    pending = ("aspm", (link, menu.aspm, target), "켜기" if target else "끄기")
            continue
        if key in (27, c.KEY_LEFT):
            menu.option, menu.details = None, False
        elif menu.details:
            if enter:
                menu.details = False
            elif key == 9:
                menu.charts = not menu.charts
        elif key in (c.KEY_UP, c.KEY_DOWN):
            menu.move(1 if key == c.KEY_DOWN else -1, s, enabled)
        elif menu.option is not None:
            if enter:
                pending, message = propose(menu.kind, menu.option, s, enabled)
                menu.option = None
        elif enter or key == c.KEY_RIGHT:
            message = menu.open(s, enabled)
        elif 0 <= key < 128 and chr(key).lower() in PAGES:
            menu.kind = PAGES[chr(key).lower()]
            message = menu.open(s, enabled)
        else:
            if key in (ord("S"), ord("T")):
                key += 32
            if key in shortcuts:
                index = shortcuts.index(key)
                menu.kind = SHORTCUTS[index]
                pending, message = choose(index, s, enabled)


def main():
    language = argparse.ArgumentParser(add_help=False)
    language.add_argument("--lang", type=normalize, choices=LANGUAGE_OPTIONS)
    select_language(language.parse_known_args()[0].lang)
    parser = argparse.ArgumentParser(description=tr("Khadas Mind 터미널 전원 관리"))
    parser.add_argument("--lang", type=normalize, choices=LANGUAGE_OPTIONS, help=tr("표시 언어"))
    parser.add_argument("--status", action="store_true", help=tr("현재 상태만 출력하고 종료"))
    args = parser.parse_args()
    try:
        locale.setlocale(locale.LC_ALL, "")
    except locale.Error:
        locale.setlocale(locale.LC_ALL, "C.UTF-8")
    monitor = Monitor()
    try:
        if args.status or not (sys.stdin.isatty() and sys.stdout.isatty()):
            time.sleep(0.25)
            display.snapshot(monitor.model, monitor.sample(), guard.status()[0])
        else:
            c.wrapper(run, monitor)
    except KeyboardInterrupt:
        pass
    except c.error as error:
        sys.exit(tr("터미널 오류 ({}). mind --status 로 상태를 확인하세요.").format(error))
