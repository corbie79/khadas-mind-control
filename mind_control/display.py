"""Multilingual terminal dashboard. All coordinates are in terminal cells."""
import curses as c
import math
import unicodedata
from datetime import datetime
from . import firmware, pcie
from .hardware import PROFILES, gpu_metrics
from .i18n import LANGUAGE_OPTIONS, NAMES, current_language, language_choice, tr

AQUA, GREEN, MUTED, GOLD, RED, PICK, WHITE = range(1, 8)
POWER = {True: "외부 전원", False: "배터리 사용", None: "전원 미확인"}
BATTERY = {"Full": "완충", "Charging": "충전 중", "Discharging": "방전 중", "Not charging": "충전 대기"}
ON = {True: "켜짐", False: "꺼짐", None: "미지원"}
ERROR_NAMES = ("교정 가능", "RxErr", "BadTLP", "비치명적", "치명적")


def palette():
    if not c.has_colors():
        return
    try:
        c.use_default_colors()
        bg = -1
    except c.error:
        bg = c.COLOR_BLACK
    shades = (81, 84, 245, 221, 210, 81, 255) if c.COLORS >= 256 else (6, 2, 7, 3, 1, 6, 7)
    for index, tone in enumerate(shades, 1):
        c.init_pair(index, 0 if index == PICK else tone, tone if index == PICK else bg)


def width(s):
    return sum(2 if unicodedata.east_asian_width(ch) in "FW" else 1 for ch in s)


def fit(text, cells):
    while text and width(text) > cells:
        text = text[:-1]
    return text


def values(s):
    return [
        ("CPU 온도", s.temp, "—" if s.temp is None else f"{s.temp:.0f} °C", RED if (s.temp or 0) >= 85 else GOLD),
        ("CPU 사용률", s.load, "—" if s.load is None else f"{s.load:.0f} %", AQUA),
        ("평균 클럭", None, "—" if s.ghz is None else f"{s.ghz:.2f} GHz", WHITE),
        ("내장 배터리", s.battery, "—" if s.battery is None else f"{s.battery} %", GREEN),
    ]


def profile(s):
    return PROFILES.get(s.epp, "혼합" if s.epp == "mixed" else s.epp or "미지원")


def pci_state(gpu):
    return {"D0": "활성 (D0)", "D3hot": "절전 (D3hot)",
            "D3cold": "깊은 절전 (D3cold)"}.get(gpu.power_state, gpu.power_state)


def gpu_values(gpu):
    if gpu is None:
        return [("eGPU", "NVIDIA 장치 미감지")]
    return [
        ("eGPU", gpu.model),
        ("PCI 주소", gpu.address),
        ("PCIe 연결", gpu.link),
        ("드라이버", gpu.driver),
        ("비디오 BIOS", gpu.bios),
        ("PCI 전원 상태", pci_state(gpu)),
        ("관리 / 런타임", f"{gpu.control or '—'} / {gpu.runtime or '—'}"),
        ("Runtime D3", gpu.runtime_d3),
    ]


def sensor_values(data):
    def metric(name, unit=""):
        return data[name] + unit if name in data else "—"

    return [
        ("GPU 온도", metric("temperature.gpu", " °C")),
        ("GPU 사용률", metric("utilization.gpu", " %")),
        ("VRAM 사용/전체", metric("memory.used", " MiB") + " / " + metric("memory.total", " MiB")),
        ("소비전력/한도", metric("power.draw", " W") + " / " + metric("power.limit", " W")),
        ("코어/메모리", metric("clocks.current.graphics", " MHz") + " / " + metric("clocks.current.memory", " MHz")),
        ("팬 속도", metric("fan.speed", " %")),
        ("성능 상태", metric("pstate")),
    ]


def timeline(history, key):
    """One slot per two seconds, ending at the most recent sensor read."""
    points = [None] * 30
    if history:
        end = history[-1][0]
        for timestamp, data in history:
            age = round((end - timestamp) / 2)
            if 0 <= age < len(points) and key in data:
                points[-1 - age] = float(data[key])
    return points


def graph_rows(points, columns, low, high):
    """Use eighth-cell blocks so small changes remain visible in five rows."""
    blocks = " ▁▂▃▄▅▆▇█"
    rows = [[] for _ in range(5)]
    for x in range(columns):
        value = points[x * len(points) // columns]
        level = 0 if value is None or value <= low else max(1, round(40 * (value - low) / (high - low)))
        for i, row in enumerate(rows):
            char = blocks[max(0, min(8, level - (4 - i) * 8))]
            if i == 4 and level == 0:
                char = "·" if value is not None else " "
            row.append(char)
    return ["".join(row) for row in rows]


def draw_charts(put, w, gpu, history, sensors):
    data, error = sensors or ({}, "센서 조회 중…")
    for y in (1, 9, 18):
        put(y, 0, "─" * w, MUTED)
    span = tr("최근 60초")
    put(2, 0, fit(gpu.model, w - width(span) - 1), WHITE, True)
    put(2, w - width(span), span, MUTED)
    for y, key, label, unit, color in (
        (3, "temperature.gpu", "GPU 온도", "°C", GOLD),
        (10, "utilization.gpu", "GPU 사용률", "%", AQUA),
    ):
        points = timeline(history, key)
        valid = [p for p in points if p is not None]
        low, high = 0, 100
        if valid and unit == "°C":
            low = max(0, math.floor((min(valid) - 3) / 5) * 5)
            high = max(low + 15, math.ceil((max(valid) + 3) / 5) * 5)
        current, previous = points[-1], points[-2]
        value = "—" if current is None else f"{current:g} {unit}"
        put(y, 0, tr(label) + "  " + value, color, True)
        if current is not None and previous is not None:
            change_unit = "°C" if unit == "°C" else tr("%p")
            put(y, 22, f"Δ {current - previous:+g} {change_unit}", WHITE)
        if valid:
            limits = f"{tr('최저')} {min(valid):g}  {tr('최고')} {max(valid):g}"
            put(y, w - width(limits), limits, MUTED)
        for i, line in enumerate(graph_rows(points, w - 6, low, high)):
            tick = {0: str(high), 4: str(low)}.get(i, "")
            put(y + 1 + i, 0, f"{tick:>3} │", MUTED)
            put(y + 1 + i, 6, line, color)
    put(16, 6, "─" * (w - 6), MUTED)
    put(17, 6, tr("{}초 전").format(60), MUTED)
    put(17, w // 2, tr("{}초 전").format(30), MUTED)
    put(17, w - width(tr("현재")), "현재", MUTED)
    if error:
        put(19, 0, error, GOLD)
    else:
        metrics = dict(sensor_values(data))
        put(19, 0, "VRAM  " + metrics["VRAM 사용/전체"], WHITE)
        put(19, w // 2, tr("전력") + "  " + metrics["소비전력/한도"], WHITE)
    put(21, 0, "Tab 상세 정보    Esc / ← / Enter 돌아가기    Q 종료")


def link_flag(value):
    return ON[value] if value is not None else "조회 불가"


def pcie_values(link):
    rows = [("D3cold " + tr("허용"), link_flag(link.d3cold))]
    rows.extend(("ASPM " + name, link_flag(value)) for name, value in link.states.items())
    rows.append(("PCIe " + tr("상위 포트"), link.port))
    for key, name in zip(pcie.COUNTERS, ERROR_NAMES):
        rows.append(("AER " + tr(name), str(link.errors.get(key, "—"))))
    return rows


def snapshot(model, s, guard):
    print(f"Khadas Mind  ·  {model}  ·  {tr(POWER[s.ac])}")
    board = firmware.detect()
    rows = [(label, value) for label, _, value, _ in values(s)]
    rows += [
        ("CPU 모드", f"{tr(profile(s))} ({s.epp})"),
        ("터보 부스트", ON[s.turbo]),
        ("절전 방지", guard),
        ("시스템 BIOS", f"{board.bios or '—'} ({board.date or '—'})"),
        ("EC 펌웨어", board.ec or "—"),
    ]
    rows += gpu_values(s.gpu)
    if s.gpu:
        data, error = gpu_metrics(s.gpu)
        rows.extend(sensor_values(data))
        if error:
            rows.append(("GPU 센서", error))
        if s.gpu.pcie:
            rows.extend(pcie_values(s.gpu.pcie))
    column = max(16, max(width(tr(label)) for label, _ in rows))
    for label, value in rows:
        label = tr(label)
        print(label.ljust(column - width(label) + len(label)), tr(value or "조회 불가"))


def draw_aspm(put, menu, link, pending, message):
    put(2, 0, f"PCIe ASPM  /  eGPU  {link.address}", WHITE, True)
    put(3, 0, "D3cold " + tr("허용") + "  " + tr(link_flag(link.d3cold)), MUTED)
    for i, (label, value) in enumerate(link.states.items()):
        tone = PICK if menu.aspm == label else WHITE
        put(5 + i, 0, f"  ASPM {label:<4}  ", tone, True)
        put(5 + i, 18, link_flag(value), AQUA if value is not None else MUTED)
    put(9, 0, "L1을 끄면 L1.1과 L1.2도 꺼집니다.", GOLD)
    put(11, 0, "AER  /  " + tr("상위 포트") + "  " + (link.port or "—"), WHITE, True)
    for i, (key, name) in enumerate(zip(pcie.COUNTERS, ERROR_NAMES)):
        count = link.errors.get(key)
        previous = menu.baseline.errors.get(key)
        put(12 + i, 1, name)
        put(12 + i, 26, str(count) if count is not None else "—", AQUA)
        if count is not None and previous is not None and count >= previous:
            delta = count - previous
            put(12 + i, 42, f"+{delta}", GOLD if delta else MUTED)
    put(17, 0, "누적 오류 / 기준 이후 증가량", MUTED)
    if pending:
        put(19, 0, f"{link.address}  ASPM {menu.aspm}  →  " + tr(pending[2]) + "?", GOLD, True)
        put(20, 0, "비공식 도구 · 위험은 사용자 부담 · DISCLAIMER.md 참조", GOLD)
        put(21, 0, "Y  관리자 권한(sudo)으로 진행     N / Esc / Enter  취소")
    else:
        put(19, 0, message or pcie.blocked(link, menu.aspm) or "eGPU 링크만 변경 · 재부팅 시 초기화될 수 있습니다.", GOLD)
        put(21, 0, "↑↓ 이동   Enter 전환   R 기준 갱신   Esc 돌아가기")


def draw_update(put, update):
    board = update.board
    put(2, 0, "시스템 펌웨어  /  USB 업데이트", WHITE, True)
    put(3, 0, f"{board.vendor} {board.product}  ·  {board.name}", AQUA)
    for y, kind, label, value in [(5, "bios", "시스템 BIOS", board.bios), (7, "ec", "EC 펌웨어", board.ec)]:
        put(y, 0, f"  {tr(label)}  ", PICK if update.kind == kind else WHITE, True)
        put(y, 18, tr("설치 버전") + "  " + (value or tr("조회 불가")), AQUA)
    if update.release:
        put(9, 0, tr("공식 파일") + "  " + update.release.filename, GREEN)
    if update.drive:
        put(11, 0, "USB  " + update.drive.path, GOLD, True)
        put(12, 0, str(update.drive.mount), GOLD)
    else:
        put(11, 0, "1  Enter로 선택한 항목의 공식 버전을 확인하세요.")
        put(12, 0, "2  새 버전이 있으면 빈 FAT32 USB(8GB 이상)를 준비하세요.")
    put(14, 0, "중요 자료를 백업하고 외부 전원을 연결하세요.", GOLD)
    put(15, 0, "앱에서 USB를 준비한 뒤 F7로 USB 부팅이 필요합니다.")
    put(16, 0, "BIOS와 EC 각각의 공식 절차는 README.md를 참조하세요.")
    put(19, 0, update.message or "USB 포맷, 재부팅, 펌웨어 기록은 자동 실행하지 않습니다.", GOLD)
    put(17, 0, "잘못된 펌웨어는 부팅 불능을 초래할 수 있습니다.", RED, True)
    if update.drive:
        put(20, 0, "비공식 도구 · 위험은 사용자 부담 · DISCLAIMER.md 참조", GOLD)
        put(21, 0, "Y  USB에 복사    N / Esc / Enter 취소    Q 종료")
    else:
        put(21, 0, "↑↓ 항목 이동    Enter 버전 확인    Esc 돌아가기    Q 종료")


def draw(win, model, s, guard, enabled, menu, pending, message, sensors=None):
    rows, cols = win.getmaxyx()
    win.erase()
    w = min(86, cols - 4)
    left, top = (cols - w) // 2, max(0, (rows - 22) // 2)

    def put(y, x, text, tone=WHITE, bold=False):
        text = tr(text)
        attr = c.color_pair(tone) if c.has_colors() else (c.A_REVERSE if tone == PICK else 0)
        text = fit(text, w - x)
        if text:
            win.addstr(top + y, left + x, text, attr | (c.A_BOLD if bold else 0))

    if rows < 22 or cols < 64:
        try:
            win.addnstr(0, 0, tr("64열 22행 이상으로 늘려주세요. Q 종료"), max(0, cols - 1))
        except c.error:
            pass
        win.refresh()
        return
    put(0, 0, "KHADAS  /  MIND", AQUA, True)
    put(0, 19, fit(model, w - 28), WHITE)
    put(0, w - 8, datetime.now().strftime("%H:%M:%S"), MUTED)
    if menu.language_index is not None:
        put(1, 0, "─" * w, MUTED)
        put(2, 0, "언어 설정", WHITE, True)
        for i, code in enumerate(LANGUAGE_OPTIONS):
            selected = i == menu.language_index
            name = tr("자동 (시스템 언어)") if code == "auto" else NAMES[code]
            put(4 + i, 0, "  " + name + " " * (22 - width(name)), PICK if selected else WHITE, selected)
            put(4 + i, 32, code, AQUA)
            if code == language_choice():
                put(4 + i, 42, "● 현재 설정", GREEN)
        put(18, 0, "─" * w, MUTED)
        if menu.language_error:
            put(19, 0, "저장 실패 · 이번 실행에만 적용됩니다.", GOLD)
        else:
            put(19, 0, "Enter를 누르면 다음 실행에도 적용됩니다.", MUTED)
        put(20, 0, "↑↓ 이동    Enter 선택    Esc 취소")
        win.refresh()
        return
    if menu.details and menu.charts and s.gpu:
        draw_charts(put, w, s.gpu, menu.history, sensors)
        win.refresh()
        return
    for y in (1, 10, 18):
        put(y, 0, "─" * w, MUTED)
    if menu.aspm:
        draw_aspm(put, menu, s.gpu.pcie, pending, message)
        win.refresh()
        return
    if menu.update:
        draw_update(put, menu.update)
        win.refresh()
        return
    if menu.details:
        rows = gpu_values(s.gpu)
        if s.gpu:
            data, error = sensors or ({}, "센서 조회 중…")
            rows += sensor_values(data)
            put(19, 0, "Runtime D3는 유휴 시 자동 절전 설정입니다.", MUTED)
            put(20, 0, error or "센서 자동 갱신 중 · — 측정값 없음", GOLD if error else MUTED)
        for i, (label, value) in enumerate(rows):
            y = 2 + i + (i >= 8)
            put(y, 0, label, WHITE, i == 0)
            put(y, 18, value or "조회 불가", AQUA if value else MUTED, i == 0)
        put(21, 0, "Tab 그래프    Esc / ← / Enter 돌아가기    Q 종료")
        win.refresh()
        return

    put(2, 0, "시스템 상태", WHITE, True)
    power = tr(POWER[s.ac]) + "  ·  " + tr(BATTERY.get(s.charging, "상태 미확인"))
    put(2, w - width(power), power, GREEN if s.ac else GOLD)
    for i, (label, val, value, color) in enumerate(values(s)):
        y = 3 + 2 * i
        put(y, 1, label)
        put(y, w - width(value), value, color, True)
        if val is not None:
            size = w - 29
            count = round(size * max(0, min(100, val)) / 100)
            put(y, 16, "━" * size, MUTED)
            put(y, 16, "━" * count, color)
        elif i == 2:
            put(y, 16, tr("터보 부스트") + "  " + tr(ON[s.turbo]), MUTED)

    if menu.option is not None:
        choices, current = menu.options(s, enabled)
        title = {"epp": "CPU 모드", "turbo": "터보 부스트", "guard": "절전 방지"}
        put(11, 0, tr("전원 제어") + "  /  " + tr(title[menu.kind]), WHITE, True)
        for i, (value, name) in enumerate(choices.items()):
            y = 13 + 2 * i
            put(y, 0, f"  {tr(name)}  ", PICK if menu.option == value else WHITE, True)
            if value == current:
                put(y, 21, "● 현재 설정", GREEN)
        put(19, 0, "Enter로 선택한 뒤 Y를 눌러야 적용됩니다.", MUTED)
        put(21, 0, "↑↓ 옵션 이동    Enter 선택    Esc / ← 돌아가기    Q 종료")
    else:
        gpu = s.gpu.model.removeprefix("NVIDIA ") if s.gpu else tr("NVIDIA 장치 미감지")
        if s.gpu and s.gpu.power_state:
            state = tr(pci_state(s.gpu))
            if width(gpu + " · " + state) > w - 20:
                state = s.gpu.power_state
            gpu = fit(gpu, w - 23 - width(state)) + " · " + state
        link = s.gpu.pcie if s.gpu else None
        l1 = link_flag(link.states["L1"]) if link else "조회 불가"
        items = [
            ("epp", "CPU 모드", profile(s)),
            ("turbo", "터보 부스트", ON[s.turbo]),
            ("guard", "절전 방지", guard),
            ("gpu", "eGPU 정보", gpu),
            ("aspm", "PCIe ASPM", "L1  " + tr(l1) + "   [A]"),
            ("firmware", "펌웨어", "BIOS / EC 업데이트"),
            ("language", "언어 설정", NAMES[current_language()] + "   [L]"),
        ]
        for i, (kind, title, value) in enumerate(items):
            y = 11 + i
            put(y, 0, f"  {tr(title)}  ", PICK if menu.kind == kind else WHITE, True)
            put(y, 18, fit(tr(value), w - 20), AQUA)
            put(y, w - 1, "›", WHITE)
        if pending:
            put(19, 0, pending[2], GOLD, True)
            put(20, 0, "비공식 도구 · 위험은 사용자 부담 · DISCLAIMER.md 참조", GOLD)
            put(21, 0, "Y  관리자 권한(sudo)으로 진행     N / Esc / Enter  취소")
        else:
            put(19, 0, message or "1–3 CPU 모드   T 터보   S 절전 방지   G GPU   F 펌웨어",
                GOLD if message else MUTED)
            put(21, 0, "↑↓ 항목 이동   Enter / → 열기   L 언어   Q 종료")
    win.refresh()
