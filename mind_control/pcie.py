"""Per-link PCIe power controls and upstream error counters for the NVIDIA GPU."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import subprocess

from .sysfs import read

DEVICES = Path("/sys/bus/pci/devices")
BDF = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[01][0-9a-f]\.[0-7]")
ATTRS = {"L1": "l1_aspm", "L1.1": "l1_1_aspm", "L1.2": "l1_2_aspm", "L0s": "l0s_aspm"}
COUNTERS = ("TOTAL_ERR_COR", "RxErr", "BadTLP", "TOTAL_ERR_NONFATAL", "TOTAL_ERR_FATAL")
VERIFIED = "ASPM 설정을 확인했습니다."


@dataclass
class Link:
    address: str
    port: str
    device_id: str
    inode: int
    states: dict[str, bool | None]
    writable: set[str]
    d3cold: bool | None
    errors: dict[str, int]

    @property
    def identity(self):
        return self.address, self.port, self.device_id, self.inode


def flag(path):
    return {"0": False, "1": True}.get(read(path))


def inspect_link(device):
    if (not BDF.fullmatch(device.name) or read(device / "vendor") != "0x10de"
            or not read(device / "class").startswith("0x03")):
        return None
    try:
        parent = device.resolve(strict=True).parent
        inode = device.stat().st_ino
        readonly = os.statvfs(device).f_flag & os.ST_RDONLY
    except OSError:
        return None
    port = parent.name if BDF.fullmatch(parent.name) and read(parent / "class").startswith("0x0604") else ""
    errors = {}
    if port:
        for suffix in ("correctable", "nonfatal", "fatal"):
            for line in read(parent / ("aer_dev_" + suffix)).splitlines():
                key, _, count = line.partition(" ")
                if key in COUNTERS and count.strip().isdigit():
                    errors[key] = int(count)
    states, writable = {}, set()
    for label, filename in ATTRS.items():
        path = device / "link" / filename
        states[label] = flag(path)
        if states[label] is not None and not readonly and port:
            try:
                if path.stat().st_mode & 0o200 and not path.is_symlink():
                    writable.add(label)
            except OSError:
                pass
    return Link(device.name, port, read(device / "device"), inode, states, writable,
                flag(device / "d3cold_allowed"), errors)


def blocked(link, label):
    if not link or link.states.get(label) is None:
        return "사용 가능한 옵션이 없습니다. 장치 상태를 확인하세요."
    if label not in link.writable:
        return "이 항목은 읽기 전용입니다."
    if label in ("L1.1", "L1.2") and not link.states[label] and not link.states["L1"]:
        return "먼저 ASPM L1을 켜세요."
    return ""


def change(expected, label, enable):
    """Recheck the approved device and state after authentication, then read back."""
    if (label not in ATTRS or not isinstance(enable, bool) or not BDF.fullmatch(expected.address)
            or blocked(expected, label) or expected.states[label] == enable):
        return "변경할 수 없는 항목입니다."
    device = DEVICES / expected.address

    def unchanged():
        current = inspect_link(device)
        return (current and current.identity == expected.identity and current.states == expected.states
                and not blocked(current, label))

    if not unchanged():
        return "설정 상태가 바뀌었습니다. 다시 선택하세요."
    subprocess.run(["/usr/bin/sudo", "-v"], check=True)
    if not unchanged():
        return "설정 상태가 바뀌었습니다. 다시 선택하세요."
    path = device / "link" / ATTRS[label]
    subprocess.run(["/usr/bin/sudo", "-n", "/usr/bin/tee", "--", str(path)],
                   input="1\n" if enable else "0\n", text=True, stdout=subprocess.DEVNULL, check=True)
    current = inspect_link(device)
    if not current or current.identity != expected.identity or current.states[label] is not enable:
        return "요청과 실제 설정이 다릅니다. 현재 값을 확인하세요."
    return VERIFIED
