"""Prepare official Khadas Mind 1 update media. Never flash or reboot."""
from dataclasses import dataclass
from http.client import HTTPException
from io import BytesIO
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
from urllib.request import urlopen
from zipfile import BadZipFile, ZipFile
from zlib import error as CompressionError

from .sysfs import read

BASE = "https://dl.khadas.com/products/mind-series"
LIMIT = 64 * 1024 * 1024


@dataclass(frozen=True)
class Board:
    vendor: str
    product: str
    name: str
    bios: str
    date: str
    ec: str

    @property
    def supported(self):
        return (self.vendor, self.product, self.name) == ("Khadas", "Mind", "Mind-K1014-PCB")


def detect(root=Path("/sys/class/dmi/id")):
    return Board(*(read(root / field) for field in (
        "sys_vendor", "product_name", "board_name", "bios_version", "bios_date", "ec_firmware_release")))


def version(value):
    if not re.fullmatch(r"[0-9]{1,3}\.[0-9]{1,3}", value):
        raise ValueError("버전 형식이 불명확해 비교할 수 없습니다.")
    return tuple(map(int, value.split(".")))


def fetch(url, limit):
    try:
        with urlopen(url, timeout=10) as response:
            if response.url != url:
                raise ValueError("공식 주소가 변경되어 다운로드를 중단했습니다.")
            data = response.read(limit + 1)
    except (OSError, HTTPException) as error:
        raise ValueError("Khadas 서버 연결 실패 · 네트워크를 확인하세요.") from error
    if len(data) > limit:
        raise ValueError("다운로드 크기가 예상 범위를 넘습니다.")
    return data


@dataclass(frozen=True)
class Release:
    kind: str
    number: str
    filename: str

    @property
    def url(self):
        return f"{BASE}/{self.kind}/mind-1/{self.filename}"


def latest(board, kind):
    if not board.supported or kind not in ("bios", "ec"):
        raise ValueError("Mind 1 K1014 보드만 지원합니다.")
    page = fetch(f"{BASE}/{kind}/mind-1/", 512 * 1024).decode("utf-8", "replace")
    pattern = rf"""href=["'](mind-{kind}-v([0-9]+\.[0-9]+)-[0-9]{{6}}\.zip)["']"""
    releases = [Release(kind, number, name) for name, number in re.findall(pattern, page)]
    if not releases:
        raise ValueError("공식 목록에서 Mind 1 파일을 찾지 못했습니다.")
    return max(releases, key=lambda item: (version(item.number), item.filename))


@dataclass(frozen=True)
class Drive:
    path: str
    mount: Path
    uuid: str


def usb_target():
    result = subprocess.run(
        ["/usr/bin/lsblk", "-bJ", "-o", "NAME,PATH,TYPE,TRAN,FSTYPE,FSVER,SIZE,MOUNTPOINT,RO,UUID"],
        capture_output=True, text=True, timeout=5, check=True)
    drives = []
    for disk in json.loads(result.stdout)["blockdevices"]:
        if disk["tran"] != "usb" or disk["type"] != "disk" or disk["ro"]:
            continue
        for part in disk.get("children", [disk]):
            mount = part.get("mountpoint")
            if (part["fstype"] == "vfat" and part["fsver"] == "FAT32" and not part["ro"]
                    and part["size"] >= 7_500_000_000 and mount and part.get("uuid")
                    and mount.startswith(("/media/", "/run/media/", "/mnt/"))):
                drives.append(Drive(part["path"], Path(mount), part["uuid"]))
    if len(drives) != 1:
        raise ValueError("8GB 이상 FAT32 USB 한 개를 마운트하세요.")
    target = drives[0]
    if not target.mount.is_mount() or not os.access(target.mount, os.W_OK):
        raise ValueError("USB 마운트와 쓰기 권한을 확인하세요.")
    if any(p.name != "System Volume Information" for p in target.mount.iterdir()):
        raise ValueError("빈 USB를 사용하세요. 기존 파일은 유지됩니다.")
    return target


def unpack(data):
    """Find the EFI folder even if the vendor ZIP has a wrapper directory."""
    with ZipFile(BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 1024 or sum(item.file_size for item in entries) > LIMIT:
            raise ValueError("압축 해제 크기 초과")
        files = {}
        for entry in entries:
            if entry.is_dir():
                continue
            path = PurePosixPath(entry.filename.replace("\\", "/"))
            if (path.is_absolute() or ".." in path.parts or ":" in str(path)
                    or stat.S_ISLNK(entry.external_attr >> 16) or path in files):
                raise ValueError("지원하지 않는 ZIP 경로입니다.")
            files[path] = entry
        loaders = [path for path in files if "/".join(path.parts[-3:]).lower() == "efi/boot/bootx64.efi"]
        if len(loaders) != 1:
            raise ValueError("USB용 EFI 부팅 파일을 확인할 수 없습니다.")
        root = loaders[0].parents[2]
        payload = {p.relative_to(root): archive.read(e) for p, e in files.items() if p.is_relative_to(root)}
        if not any(len(p.parts) == 1 and p.suffix.lower() == ".nsh" and payload[p] for p in payload):
            raise ValueError("USB용 업데이트 스크립트를 확인하세요.")
        if not payload[loaders[0].relative_to(root)] or len({str(p).casefold() for p in payload}) != len(payload):
            raise ValueError("EFI 파일이 비어 있거나 파일 이름이 중복됩니다.")
        return payload


def prepare(release, drive):
    board = detect()
    if not board.supported or release.kind not in ("bios", "ec"):
        raise ValueError("지원하지 않는 기기입니다.")
    if version(release.number) <= version(getattr(board, release.kind)):
        raise ValueError("더 새로운 버전만 준비할 수 있습니다.")
    payload = unpack(fetch(release.url, LIMIT))
    # Pin the mount while copying. Never recreate a mount path after unplug.
    fd = os.open(drive.mount, os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        root = Path(f"/proc/self/fd/{fd}")
        if usb_target() != drive or not root.samefile(drive.mount):
            raise ValueError("USB 대상이 바뀌었습니다. 다시 확인하세요.")
        # Keep incomplete media unbootable until all other files are verified.
        for path in sorted(payload, key=lambda p: str(p).lower() == "efi/boot/bootx64.efi"):
            dest = root / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            with dest.open("xb") as output:
                output.write(payload[path])
                output.flush()
                os.fsync(output.fileno())
            if dest.read_bytes() != payload[path]:
                raise OSError("USB 검증 실패")
    finally:
        os.close(fd)


@dataclass
class UpdateMenu:
    board: Board
    kind: str = "bios"
    release: Release | None = None
    drive: Drive | None = None
    message: str = ""

    def reset(self):
        self.drive = self.release = None
        self.message = ""

    def check(self):
        self.reset()
        try:
            self.release = latest(self.board, self.kind)
            current = version(getattr(self.board, self.kind))
            if version(self.release.number) <= current:
                self.message = "공식 목록에 더 새로운 버전이 없습니다."
                return
            self.drive = usb_target()
            self.message = "위 USB에 업데이트 파일을 복사할까요?"
        except ValueError as error:
            self.message = str(error)
        except (OSError, subprocess.SubprocessError):
            self.message = "USB를 확인할 수 없습니다."

    def confirm(self):
        if not self.drive or not self.release:
            return
        drive, self.drive = self.drive, None
        try:
            prepare(self.release, drive)
            self.message = "USB 준비 완료 · 공식 안내에 따라 F7로 부팅하세요."
        except ValueError as error:
            self.message = str(error)
        except (OSError, BadZipFile, CompressionError, EOFError, subprocess.SubprocessError, RuntimeError):
            self.message = "준비 실패 · 이 USB로 부팅하지 마세요."
