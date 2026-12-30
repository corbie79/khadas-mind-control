"""Read Linux sensors without privileges. Never write to sysfs."""
from dataclasses import dataclass
from pathlib import Path
import re
import subprocess
from .i18n import tr
from .pcie import Link, inspect_link
from .sysfs import read

PROFILES = {"power": "저소음", "balance_performance": "균형", "performance": "고성능"}
EPP = "energy_performance_preference"


def number(path):
    try:
        return int(read(path))
    except ValueError:
        return None


def cpu_ticks(path):
    lines = read(path).splitlines()
    if not lines or not lines[0].startswith("cpu "):
        return None
    fields = list(map(int, lines[0].split()[1:9]))
    return sum(fields), fields[3] + fields[4]


def usage(old, new):
    if not old or not new or new[0] <= old[0]:
        return None
    percent = 100 * (1 - (new[1] - old[1]) / (new[0] - old[0]))
    return max(0, min(100, percent))


@dataclass
class GPU:
    model: str
    address: str
    driver: str
    power_state: str
    control: str
    runtime: str
    runtime_d3: str
    link: str = ""
    bios: str = ""
    pcie: Link | None = None

    @property
    def awake(self):
        return self.power_state == "D0" and self.runtime not in ("suspended", "suspending")


GPU_FIELDS = ("temperature.gpu", "utilization.gpu", "memory.used", "memory.total",
              "power.draw", "power.limit", "clocks.current.graphics", "clocks.current.memory",
              "fan.speed", "pstate")


def gpu_metrics(gpu):
    """Query only the selected active GPU. Avoid waking a sleeping device."""
    if not gpu or not gpu.awake:
        return {}, "절전 중이거나 전원 상태를 확인할 수 없습니다."
    try:
        result = subprocess.run(
            ["/usr/bin/nvidia-smi", "--id=" + gpu.address, "--query-gpu=" + ",".join(GPU_FIELDS),
             "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=2)
    except subprocess.TimeoutExpired:
        return {}, "nvidia-smi 응답 시간 초과"
    except OSError:
        return {}, "nvidia-smi 실행 불가"
    if result.returncode == 9:
        return {}, "nvidia-smi가 드라이버와 통신하지 못했습니다 (코드 9)."
    if result.returncode:
        return {}, tr("nvidia-smi 조회 실패 (코드 {})").format(result.returncode)
    fields = result.stdout.strip().split(",")
    if len(fields) != len(GPU_FIELDS):
        return {}, "nvidia-smi 응답 형식 오류"
    data = {key: val.strip() for key, val in zip(GPU_FIELDS, fields)
            if re.fullmatch(r"P\d+" if key == "pstate" else r"\d{1,9}(?:\.\d+)?", val.strip())}
    return data, "" if data else "센서 값 조회 불가"


def gpu_status(sys, proc):
    """Find the Mind's NVIDIA display controller, ignoring HDMI audio."""
    for device in sorted((sys / "bus/pci/devices").glob("*")):
        if read(device / "vendor") != "0x10de" or not read(device / "class").startswith("0x03"):
            continue
        info = proc / "driver/nvidia/gpus" / device.name
        information = read(info / "information")
        model = re.search(r"^Model:[ \t]*(.+)", information, re.M)
        bios = re.search(r"^Video BIOS:[ \t]*(.+)", information, re.M)
        d3 = re.search(r"^Runtime D3 status:[ \t]*(.+)", read(info / "power"), re.M)
        driver = re.search(r"^DRIVER=(.+)", read(device / "uevent"), re.M)
        name = driver[1] if driver else ""
        if name == "nvidia":
            name = f"nvidia {read(sys / 'module/nvidia/version')}".strip()
        gpu = GPU(model[1] if model else f"NVIDIA {read(device / 'device')}".strip(),
                   device.name, name, read(device / "power_state"),
                   read(device / "power/control"), read(device / "power/runtime_status"),
                   d3[1] if d3 else "", bios=bios[1] if bios else "", pcie=inspect_link(device))
        if gpu.awake:
            lanes = number(device / "current_link_width")
            speed = read(device / "current_link_speed").removesuffix(" PCIe")
            if lanes and lanes <= 32 and speed:
                gpu.link = f"×{lanes} · {speed}"
        return gpu
    return None


@dataclass
class State:
    load: float | None
    ghz: float | None
    temp: float | None
    battery: int | None
    charging: str
    ac: bool | None
    epp: str
    available: set[str]
    turbo: bool | None
    gpu: GPU | None = None


class Monitor:
    def __init__(self, sys=Path("/sys"), proc=Path("/proc")):
        self.sys = sys
        self.proc = proc
        self.cpu = sys / "devices/system/cpu"
        self.power = sys / "class/power_supply"
        self.stat = proc / "stat"
        self.previous = cpu_ticks(self.stat)
        model = re.search(r"model name\s+: (.+)", read(proc / "cpuinfo"))
        self.model = model[1].replace("13th Gen ", "").replace("(R)", "").replace("(TM)", "") if model else "CPU"
        self.sensor = next((
            label.with_name(label.name.replace("_label", "_input"))
            for chip in (sys / "class/hwmon").glob("hwmon*") if read(chip / "name") == "coretemp"
            for label in chip.glob("temp*_label") if read(label).startswith("Package id")
        ), None)

    def sample(self):
        ticks = cpu_ticks(self.stat)
        load = usage(self.previous, ticks)
        self.previous = ticks
        temp = number(self.sensor) if self.sensor else None
        policies = list((self.cpu / "cpufreq").glob("policy[0-9]*"))
        freqs = [f for p in policies if (f := number(p / "scaling_cur_freq"))]
        prefs = {read(p / EPP) for p in policies}
        epp = next(iter(prefs)) if len(prefs) == 1 else ("mixed" if prefs else "")
        available = set(PROFILES) if policies else set()
        for p in policies:
            available.intersection_update(read(p / "energy_performance_available_preferences").split())
        turbo = {"1": False, "0": True}.get(read(self.cpu / "intel_pstate/no_turbo"))
        capacity, status, mains = None, "", []
        for item in sorted(self.power.glob("*")):
            kind = read(item / "type")
            if kind == "Battery" and read(item / "scope") != "Device" and capacity is None:
                capacity = number(item / "capacity")
                status = read(item / "status")
            if kind == "Mains":
                mains.append(number(item / "online"))
        ac = True if 1 in mains else (False if mains and all(v == 0 for v in mains) else None)
        return State(load, sum(freqs) / len(freqs) / 1e6 if freqs else None,
                     temp / 1000 if temp is not None else None, capacity, status, ac, epp, available, turbo,
                     gpu_status(self.sys, self.proc))


def command_for(choice, value):
    if choice == "turbo" and isinstance(value, bool):
        args = ["-t", str(int(value))]
    elif choice == "epp" and value in PROFILES:
        args = ["-e", value]
    else:
        raise ValueError("지원하지 않는 설정입니다")
    return ["/usr/bin/sudo", "/usr/bin/cpupower", "-c", "all", "set", *args]
