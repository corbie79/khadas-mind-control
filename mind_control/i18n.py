"""Korean source messages with offline translations for the terminal UI."""
from functools import lru_cache
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

NAMES = {
    "ko": "한국어",
    "en-US": "English (US)",
    "en-GB": "English (UK)",
    "ja": "日本語",
    "zh-TW": "繁體中文（台灣）",
    "zh-CN": "简体中文（中国）",
    "fr": "Français",
    "mn": "Монгол",
    "de": "Deutsch",
    "es": "Español",
    "pt-BR": "Português (Brasil)",
    "ru": "Русский",
}
LANGUAGES = tuple(NAMES)
LANGUAGE_OPTIONS = ("auto", *LANGUAGES)
_language = "ko"
_choice = "ko"


def normalize(value):
    """Map POSIX and BCP 47 locale names to a supported menu entry."""
    tag = value.split(".")[0].split("@")[0].lower().replace("_", "-")
    language, *parts = tag.split("-")
    if language == "zh":
        if "hant" in parts or ("hans" not in parts and {"tw", "hk", "mo"}.intersection(parts)):
            return "zh-TW"
        return "zh-CN"
    if language == "en":
        return "en-GB" if "gb" in parts or "uk" in parts else "en-US"
    if language == "pt":
        return "pt-BR"
    return language


def preference_path():
    root = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if not root.is_absolute():
        root = Path.home() / ".config"
    return root / "mind-control" / "language"


def saved_language():
    try:
        code = preference_path().read_text(encoding="utf-8").strip()
    except (OSError, UnicodeError, RuntimeError):
        return "auto"
    return code if code in LANGUAGE_OPTIONS else "auto"


def save_language(code):
    """Store only an explicit menu selection, never a startup override."""
    if code not in LANGUAGE_OPTIONS:
        raise ValueError(code)
    path = preference_path()
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = NamedTemporaryFile(dir=path.parent, mode="w", encoding="utf-8", delete=False)
    try:
        with tmp:
            tmp.write(code + "\n")
        os.replace(tmp.name, path)
    except OSError:
        Path(tmp.name).unlink(missing_ok=True)
        raise


def select_language(choice=None):
    global _language, _choice
    choice = normalize(choice or os.getenv("MIND_LANG") or saved_language())
    _choice = choice if choice in LANGUAGES else "auto"
    if _choice == "auto":
        locale = next((os.environ[key] for key in ("LC_ALL", "LC_MESSAGES", "LANG")
                       if os.environ.get(key)), "")
        choice = normalize(locale)
    _language = choice if choice in LANGUAGES else "ko"


def current_language():
    return _language


def language_choice():
    return _choice


@lru_cache(maxsize=None)
def catalog(language):
    if language == "ko":
        return {}
    if language == "en-US":
        return EN
    if language == "en-GB":
        return {key: value.replace("canceled", "cancelled").replace("Canceled", "Cancelled")
                for key, value in EN.items()}
    if language not in LANGUAGES:
        raise ValueError(language)
    path = Path(__file__).with_name("locales") / f"{language}.json"
    return json.loads(path.read_text(encoding="utf-8"))


def tr(text):
    return catalog(_language).get(text, text)


EN = {
    "Khadas Mind 터미널 전원 관리": "Khadas Mind terminal power manager",
    "현재 상태만 출력하고 종료": "print current status and exit",
    "표시 언어 (기본값은 자동)": "display language (default: auto)",
    "터미널 오류 ({}). mind --status 로 상태를 확인하세요.": "Terminal error ({}). Try mind --status.",
    "64열 22행 이상으로 늘려주세요. Q 종료": "Resize to 64x22 or larger | Q quit",
    "외부 전원": "AC power", "배터리 사용": "On battery", "전원 미확인": "Power unknown",
    "완충": "Full", "충전 중": "Charging", "방전 중": "Discharging", "충전 대기": "Not charging",
    "켜짐": "On", "꺼짐": "Off", "미지원": "Unsupported", "혼합": "Mixed",
    "켜기": "Enable", "끄기": "Disable", "상태 미확인": "Unknown",
    "저소음": "Quiet", "균형": "Balanced", "고성능": "Performance",
    "시스템 상태": "System", "CPU 온도": "CPU temp", "CPU 사용률": "CPU usage",
    "평균 클럭": "Avg clock", "내장 배터리": "Battery", "CPU 모드": "CPU mode",
    "터보 부스트": "Turbo Boost", "절전 방지": "Keep awake", "전원 제어": "Power controls",
    "● 현재 설정": "● Current", "조회 불가": "Unavailable",
    "Enter로 선택한 뒤 Y를 눌러야 적용됩니다.": "Select with Enter, then press Y to apply.",
    "↑↓ 옵션 이동    Enter 선택    Esc / ← 돌아가기    Q 종료": "↑↓ Options    Enter Select    Esc / ← Back    Q Quit",
    "Y  관리자 권한(sudo)으로 진행     N / Esc / Enter  취소": "Y Apply with sudo    N / Esc / Enter Cancel",
    "1–3 CPU 모드   T 터보   S 절전 방지   G GPU   F 펌웨어": "1–3 CPU mode   T Turbo   S Keep awake   G GPU   F Firmware",
    "↑↓ 항목 이동   Enter / → 열기   L 언어   Q 종료": "↑↓ Move   Enter / → Open   L Language   Q Quit",
    "사용 가능한 옵션이 없습니다. 장치 상태를 확인하세요.": "No options available. Check device status.",
    "이 CPU에서 사용할 수 없는 모드입니다.": "Mode unavailable on this CPU.",
    "이미 선택한 모드입니다.": "This mode is already active.",
    "전체 CPU를 저소음 모드로 변경할까요?": "Set all CPUs to Quiet mode?",
    "전체 CPU를 균형 모드로 변경할까요?": "Set all CPUs to Balanced mode?",
    "전체 CPU를 고성능 모드로 변경할까요?": "Set all CPUs to Performance mode?",
    "터보 부스트 상태를 읽을 수 없습니다.": "Cannot read Turbo Boost status.",
    "이미 적용된 설정입니다.": "This setting is already active.",
    "터보 부스트를 켤까요?": "Enable Turbo Boost?",
    "터보 부스트를 끌까요?": "Disable Turbo Boost?",
    "변경할 수 없는 항목입니다.": "This item is read-only.",
    "서비스 상태를 확인할 수 없어 변경하지 않았습니다.": "Service status unknown. No changes made.",
    "외부 전원 절전 방지 서비스를 설치하고 자동 시작할까요?": "Install and enable the AC keep-awake service?",
    "절전 방지 서비스를 중지하고 자동 시작을 끌까요?": "Stop and disable the keep-awake service?",
    "관리자 권한이 필요합니다. 인증 요청이 뜨면 터미널에서 입력하세요.": "Admin rights required. Authenticate at the terminal if prompted.",
    "서비스 명령 완료 · 위에서 실제 잠금 상태를 확인하세요.": "Command complete. Check the sleep inhibitor above.",
    "요청과 실제 설정이 다릅니다. 현재 값을 확인하세요.": "Setting differs from request. Check current value.",
    "CPU 설정을 적용했습니다.": "CPU settings applied.",
    "변경 실패 또는 취소": "Change failed or canceled",
    "Enter 키로 돌아갑니다.": "Press Enter to return.",
    "변경이 완료되지 않았습니다. 현재 상태를 확인하세요.": "Change incomplete. Check current status.",
    "설정 상태가 바뀌었습니다. 다시 선택하세요.": "Settings changed. Select again.",
    "취소했습니다.": "Canceled.",
    "ADP1 미지원": "ADP1 unavailable", "꺼짐 · 외부 전원 전용": "Off · AC only",
    "기존 서비스 확인 필요": "Check existing service", "서비스 조회 불가": "Service unavailable",
    "중지됨 · 자동 시작 켜짐": "Stopped · autostart on", "실행 중 · 잠금 조회 불가": "Running · lock unknown",
    "작동 중 · 외부 전원": "Active · AC power", "전원 대기 중": "Waiting for AC",
    "실행 중 · 잠금 미확인": "Running · lock unconfirmed", "상태 확인 불가": "Status unavailable",
    "기존 서비스 상태를 확인하세요.": "Check existing service status.",
    "지원하지 않는 설정입니다": "Unsupported setting",
    "eGPU 정보": "eGPU monitor", "NVIDIA 장치 미감지": "No NVIDIA GPU detected",
    "활성 (D0)": "Active (D0)", "절전 (D3hot)": "Sleep (D3hot)", "깊은 절전 (D3cold)": "Deep sleep (D3cold)",
    "PCI 주소": "PCI address", "PCIe 연결": "PCIe link", "드라이버": "Driver",
    "비디오 BIOS": "Video BIOS", "PCI 전원 상태": "PCI power", "관리 / 런타임": "Policy / runtime",
    "GPU 온도": "GPU temp", "GPU 사용률": "GPU usage", "VRAM 사용/전체": "VRAM used/total",
    "소비전력/한도": "Power / limit", "코어/메모리": "Core / memory", "팬 속도": "Fan speed",
    "성능 상태": "P-state", "GPU 센서": "GPU sensors",
    "센서 조회 중…": "Reading sensors…", "센서 자동 갱신 중 · — 측정값 없음": "Auto-refreshing · — unavailable",
    "Runtime D3는 유휴 시 자동 절전 설정입니다.": "Runtime D3 controls automatic sleep when idle.",
    "Tab 그래프    Esc / ← / Enter 돌아가기    Q 종료": "Tab Charts    Esc / ← / Enter Back    Q Quit",
    "Tab 상세 정보    Esc / ← / Enter 돌아가기    Q 종료": "Tab Details    Esc / ← / Enter Back    Q Quit",
    "절전 중이거나 전원 상태를 확인할 수 없습니다.": "GPU asleep or power state unknown.",
    "nvidia-smi 응답 시간 초과": "nvidia-smi timed out",
    "nvidia-smi 실행 불가": "Cannot run nvidia-smi",
    "nvidia-smi가 드라이버와 통신하지 못했습니다 (코드 9).": "nvidia-smi cannot reach the driver (code 9).",
    "nvidia-smi 조회 실패 (코드 {})": "nvidia-smi failed (code {})",
    "nvidia-smi 응답 형식 오류": "Invalid nvidia-smi response",
    "센서 값 조회 불가": "Sensor data unavailable",
    "최근 60초": "Last 60 s", "현재": "Now", "{}초 전": "{}s ago",
    "최저": "Min", "최고": "Max", "전력": "Power", "%p": "pp",
    "펌웨어": "Firmware", "BIOS / EC 업데이트": "BIOS / EC update",
    "시스템 펌웨어  /  USB 업데이트": "System firmware  /  USB update",
    "시스템 BIOS": "System BIOS", "EC 펌웨어": "EC firmware",
    "설치 버전": "Installed", "공식 파일": "Official file",
    "1  Enter로 선택한 항목의 공식 버전을 확인하세요.": "1  Press Enter to check the official version.",
    "2  새 버전이 있으면 빈 FAT32 USB(8GB 이상)를 준비하세요.": "2  For updates, use an empty FAT32 USB drive (8 GB+).",
    "중요 자료를 백업하고 외부 전원을 연결하세요.": "Back up important files and connect AC power.",
    "앱에서 USB를 준비한 뒤 F7로 USB 부팅이 필요합니다.": "After preparing the USB, press F7 at boot to select it.",
    "BIOS와 EC 각각의 공식 절차는 README.md를 참조하세요.": "See README.md for the official BIOS and EC instructions.",
    "USB 포맷, 재부팅, 펌웨어 기록은 자동 실행하지 않습니다.": "No automatic formatting, rebooting or flashing.",
    "Y  USB에 복사    N / Esc / Enter 취소    Q 종료": "Y Copy to USB    N / Esc / Enter Cancel    Q Quit",
    "↑↓ 항목 이동    Enter 버전 확인    Esc 돌아가기    Q 종료": "↑↓ Move    Enter Check version    Esc Back    Q Quit",
    "USB 준비 중…": "Preparing USB…", "Khadas 공식 버전 조회 중…": "Checking official releases…",
    "버전 형식이 불명확해 비교할 수 없습니다.": "Cannot compare unknown version format.",
    "공식 주소가 변경되어 다운로드를 중단했습니다.": "Official URL changed. Download canceled.",
    "Khadas 서버 연결 실패 · 네트워크를 확인하세요.": "Cannot reach Khadas. Check your network.",
    "다운로드 크기가 예상 범위를 넘습니다.": "Download exceeds size limit.",
    "Mind 1 K1014 보드만 지원합니다.": "Only Mind 1 K1014 boards are supported.",
    "공식 목록에서 Mind 1 파일을 찾지 못했습니다.": "Mind 1 release missing from official list.",
    "8GB 이상 FAT32 USB 한 개를 마운트하세요.": "Mount one FAT32 USB drive (8 GB or larger).",
    "USB 마운트와 쓰기 권한을 확인하세요.": "Check USB mount and write permissions.",
    "빈 USB를 사용하세요. 기존 파일은 유지됩니다.": "Use an empty USB drive. Existing files are preserved.",
    "압축 해제 크기 초과": "Archive exceeds extraction limit",
    "지원하지 않는 ZIP 경로입니다.": "Invalid ZIP path.",
    "USB용 EFI 부팅 파일을 확인할 수 없습니다.": "Cannot identify the USB EFI boot loader.",
    "USB용 업데이트 스크립트를 확인하세요.": "Check the USB update script.",
    "EFI 파일이 비어 있거나 파일 이름이 중복됩니다.": "Empty EFI file or duplicate names.",
    "지원하지 않는 기기입니다.": "Unsupported device.",
    "더 새로운 버전만 준비할 수 있습니다.": "Only newer releases can be prepared.",
    "USB 대상이 바뀌었습니다. 다시 확인하세요.": "USB target changed. Check again.",
    "USB 검증 실패": "USB verification failed",
    "공식 목록에 더 새로운 버전이 없습니다.": "No newer official release found.",
    "위 USB에 업데이트 파일을 복사할까요?": "Copy update files to the USB drive shown above?",
    "USB를 확인할 수 없습니다.": "Cannot verify the USB drive.",
    "USB 준비 완료 · 공식 안내에 따라 F7로 부팅하세요.": "USB ready. Follow the official F7 boot instructions.",
    "준비 실패 · 이 USB로 부팅하지 마세요.": "Preparation failed. Do not boot from this drive.",
    "표시 언어": "Language",
    "↑↓ 이동    Enter 선택    Esc 취소": "↑↓ Move    Enter Select    Esc Cancel",
    "비공식 도구 · 위험은 사용자 부담 · DISCLAIMER.md 참조": "Unofficial · Use at your own risk · See DISCLAIMER.md",
    "잘못된 펌웨어는 부팅 불능을 초래할 수 있습니다.": "Incorrect firmware can prevent the system from booting.",
    "이 항목은 읽기 전용입니다.": "This setting is read-only.",
    "먼저 ASPM L1을 켜세요.": "Enable ASPM L1 first.",
    "ASPM 설정을 확인했습니다.": "ASPM change verified.",
    "교정 가능": "Correctable",
    "비치명적": "Non-fatal",
    "치명적": "Fatal",
    "허용": "allowed",
    "상위 포트": "Upstream port",
    "L1을 끄면 L1.1과 L1.2도 꺼집니다.": "Turning off L1 also disables L1.1 and L1.2.",
    "누적 오류 / 기준 이후 증가량": "Total errors / increase since baseline",
    "eGPU 링크만 변경 · 재부팅 시 초기화될 수 있습니다.": "eGPU link only · Changes may reset on reboot.",
    "↑↓ 이동   Enter 전환   R 기준 갱신   Esc 돌아가기": "↑↓ Move   Enter Toggle   R New baseline   Esc Back",
    "언어 설정": "Language",
    "자동 (시스템 언어)": "Auto (system)",
    "저장 실패 · 이번 실행에만 적용됩니다.": "Could not save. Applies only to this session.",
    "Enter를 누르면 다음 실행에도 적용됩니다.": "Press Enter to use this language on future launches."
}
