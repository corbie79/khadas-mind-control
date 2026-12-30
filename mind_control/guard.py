"""Manage only our own systemd unit. A running unit may be waiting for AC."""
from pathlib import Path
import subprocess

UNIT = "mind-awake.service"
SOURCE = Path(__file__).resolve().parents[1] / "systemd" / UNIT
TARGET = Path("/etc/systemd/system") / UNIT
AC = Path("/sys/class/power_supply/ADP1/online")


def status():
    if not AC.exists():
        return "ADP1 미지원", None
    if not TARGET.exists() and not TARGET.is_symlink():
        return "꺼짐 · 외부 전원 전용", False
    try:
        if TARGET.is_symlink() or TARGET.read_bytes() != SOURCE.read_bytes():
            return "기존 서비스 확인 필요", None
        result = subprocess.run(
            ["/usr/bin/systemctl", "show", UNIT, "-p", "ActiveState", "-p", "UnitFileState"],
            capture_output=True, text=True, timeout=2)
        if result.returncode:
            return "서비스 조회 불가", None
        info = dict(line.split("=", 1) for line in result.stdout.splitlines() if "=" in line)
        autostart = info.get("UnitFileState") == "enabled"
        if info.get("ActiveState") != "active":
            return ("중지됨 · 자동 시작 켜짐", True) if autostart else ("꺼짐", False)
        locks = subprocess.run(["/usr/bin/systemd-inhibit", "--list", "--no-legend", "--no-pager"],
                               capture_output=True, text=True, timeout=2)
        if locks.returncode:
            return "실행 중 · 잠금 조회 불가", True
        if any(line.split()[:1] == ["mind-awake"] for line in locks.stdout.splitlines()):
            return "작동 중 · 외부 전원", True
        return ("전원 대기 중" if AC.read_text().strip() == "0" else "실행 중 · 잠금 미확인"), True
    except (OSError, subprocess.TimeoutExpired):
        return "상태 확인 불가", None


def change(enable):
    _, current = status()
    if current is None:
        raise RuntimeError("기존 서비스 상태를 확인하세요.")
    if current == enable:
        return
    if enable and not TARGET.exists():
        subprocess.run(["/usr/bin/sudo", "/usr/bin/install", "-m", "0644",
                        str(SOURCE), str(TARGET)], check=True)
    subprocess.run(["/usr/bin/sudo", "/usr/bin/systemctl", "enable" if enable else "disable",
                    "--now", UNIT], check=True)
