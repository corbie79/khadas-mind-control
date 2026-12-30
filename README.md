# Khadas Mind Control

**Unofficial Ubuntu terminal utility for the first-generation Khadas Mind.** Monitor CPU, battery and NVIDIA eGPU activity, adjust CPU and PCIe power settings, track PCIe errors and prepare BIOS or EC update media.

> [!WARNING]
> **Use at your own risk.** Power changes can affect system stability. Incorrect firmware can prevent booting and cause data loss. Read the [safety, warranty and liability notice](DISCLAIMER.md#english) before making changes.
>
> **비공식 도구입니다.** CPU 설정 변경과 절전 방지는 발열 및 안정성에 영향을 줄 수 있습니다. 잘못된 펌웨어 작업으로 부팅이 불가능해지거나 데이터가 손실될 수 있습니다. 사용 전 [안전 수칙과 보증 및 책임의 한계](DISCLAIMER.md)를 확인하세요.

## 설치와 실행

Khadas Mind 1세대 i7-1360P와 ADP1 전원 입력을 기준으로 만든 Ubuntu용 터미널 도구입니다. Python 3.10 이상과 표준 라이브러리의 curses를 사용합니다. UTF-8 터미널에서 64열 22행 이상을 권장합니다. 일반 사용자로 실행하세요.

```bash
git clone https://github.com/corbie79/khadas-mind-control.git
cd khadas-mind-control
./mind --status
./mind
```

별도 빌드나 pip 패키지는 필요 없습니다. CPU 변경에는 `cpupower`, 절전 방지에는 systemd와 logind, NVIDIA 센서에는 `nvidia-smi`, 업데이트 USB 확인에는 `lsblk`가 필요합니다. CPU, 절전 방지 서비스, ASPM 설정 변경에만 `sudo`를 사용합니다. 아래 예시의 `mind`는 저장소에서 `./mind`로 실행할 수 있습니다.

## 언어 선택 / Languages

메인 화면 맨 아래 **언어 설정**에서 Enter를 누르거나 **L**을 누르세요. ↑↓로 언어를 고르고 Enter로 적용하고 저장합니다. Esc는 취소합니다. **자동 (시스템 언어)**을 선택하면 터미널 로캘을 따릅니다. 지원하지 않는 로캘은 한국어로 표시합니다. 언어를 바꿔도 GPU 그래프 기록과 현재 메뉴는 유지됩니다.

선택한 언어는 `~/.config/mind-control/language`에 저장합니다. `XDG_CONFIG_HOME`이 절대 경로이면 해당 경로를 `~/.config` 대신 사용합니다. 저장에 실패하면 이번 실행에만 적용됩니다. 시작 시에는 `--lang` 옵션, `MIND_LANG` 환경 변수, 저장한 언어, 터미널 로캘 순서로 적용합니다.

Open **Language** at the bottom of the main menu or press **L**. Use ↑↓ and press Enter to apply and save your choice. Esc cancels. Choose **Auto (system)** to follow the terminal locale. Press **G** for live GPU charts, **Tab** for details, **A** for eGPU link power and PCIe errors, and **F** for firmware. Press **Q** to quit.

| 언어 / Language | Code | 언어 / Language | Code |
| --- | --- | --- | --- |
| 한국어 | `ko` | Français | `fr` |
| English (US) | `en-US` or `en` | Монгол | `mn` |
| English (UK) | `en-GB` | Deutsch | `de` |
| 日本語 | `ja` | Español | `es` |
| 繁體中文（台灣） | `zh-TW` | Português (Brasil) | `pt-BR` |
| 简体中文（中国） | `zh-CN` | Русский | `ru` |

```bash
./mind --lang ja
./mind --lang zh-TW --status
MIND_LANG=en-GB ./mind
```

## 조작법

메인 화면에서 ↑↓로 CPU 모드, 터보 부스트, 절전 방지, eGPU 정보, PCIe ASPM, 펌웨어, 언어 설정 중 하나를 고르고 Enter로 엽니다. 예를 들어 CPU 모드에서 Enter를 누르면 현재 설정에 ●가 표시됩니다. ↑↓로 원하는 모드를 고르고 Enter를 누른 뒤 Y로 적용합니다.

| 키 | 기능 |
| --- | --- |
| ↑↓ | 항목 또는 옵션 이동 |
| Enter, → | 메인 화면에서 옵션이나 상세 정보 열기 |
| Enter | 옵션 선택 후 확인 화면 열기 또는 언어 설정 저장 |
| Esc, ← | 옵션이나 상세 정보에서 돌아가기 |
| 1, 2, 3 | 메인 화면에서 CPU 저소음, 균형, 고성능 변경 확인 |
| T, S | 메인 화면에서 터보 부스트, 절전 방지 전환 확인 |
| G, F | 메인 화면에서 eGPU 정보, BIOS/EC 펌웨어 열기 |
| Tab | GPU 그래프와 상세 정보 전환 |
| A | 메인 화면에서 eGPU 링크 ASPM 설정과 PCIe 오류 열기 |
| R | ASPM 화면에서 오류 증가량의 기준 갱신 |
| L | 표시 언어 선택 |
| Y | 표시된 변경을 승인하고 관리자 권한으로 진행 |
| N, Esc, Enter | 확인 화면에서 변경 취소 |
| Q | 종료 |

CPU, 서비스, ASPM 설정 변경마다 Y를 눌러 승인해야 합니다. 인증이 필요하면 터미널에서 `sudo`가 비밀번호를 요청합니다. 앱은 비밀번호를 읽거나 저장하지 않습니다. 기존 인증이 유효하면 비밀번호 입력을 생략할 수 있습니다. 인증 도중에는 Ctrl+C로 취소할 수 있습니다.

CPU 설정은 `cpupower`로 전체 CPU에 적용합니다. 모드별 EPP 값은 `power`, `balance_performance`, `performance`입니다. 저소음은 CPU의 전력 선호도를 조절합니다. 팬 속도를 직접 제어하지 않습니다. CPU 설정은 재부팅하거나 다른 전원 관리 도구가 작동하면 바뀔 수 있습니다.

## eGPU 정보

**G**를 누르면 GPU 온도와 사용률을 약 2초 간격으로 측정해 최근 60초를 그래프로 그립니다. 오른쪽이 최신 값입니다. **Δ**는 직전 측정과의 차이입니다. 예를 들어 사용률이 20%에서 35%로 오르면 `+15 %p`로 표시합니다. 온도 눈금은 최근 범위에 맞춰 조정하고 사용률은 0~100%로 고정합니다.

측정값이 없으면 해당 칸을 비우고 실제 0%는 점으로 표시합니다. **Tab**으로 상세 정보를 보는 동안에도 그래프가 갱신됩니다. GPU 화면을 나가거나 장치가 절전 상태로 바뀌면 기록이 초기화됩니다. `--status`는 현재 수치만 출력합니다.

<details>
<summary>64열 터미널 그래프 예시 (모의 센서 값)</summary>

```text
  NVIDIA GeForce RTX 5060 Ti                         최근 60초
  GPU 온도  57 °C       Δ -2 °C               최저 38  최고 62
   65 │ ▄▄▄▄▃▃                                    ▁▁▄▄▄▄▄▃▃
      │ ████████▄▁▁                           ▄▄█████████████▅
      │ ███████████▅▅▁▁                    ▄██████████████████
      │ ███████████████▅▅▁           ▁▁▅▅█████████████████████
   35 │ ██████████████████▇▇▅▅▄▄▄▄▅▇▇█████████████████████████
  ────────────────────────────────────────────────────────────
  GPU 사용률  35 %      Δ -14 %p               최저 3  최고 87
  100 │         ▂▃▃▁▁                             ▂▂▃▁▁
      │     ▄▄███████▆▆▂▂                     ▅▅███████▆▆▁▁
      │ ▂▂███████████████▄                 ▃███████████████▄▄
      │ ██████████████████▇▇▂▂           ▅▅██████████████████▆
    0 │ ██████████████████████▅▅▂▂▁▂▂▄▄███████████████████████
        ──────────────────────────────────────────────────────
        60초 전                 30초 전                   현재
```

</details>

**G**를 누르거나 `./mind --status`를 실행하면 PCI 목록에서 처음 발견한 NVIDIA 그래픽 장치의 모델, PCIe 연결, 드라이버, 비디오 BIOS와 전원 설정을 읽습니다. Mind Graphics를 연결한 환경을 기준으로 합니다.

**PCI 전원 상태**는 현재 상태입니다. D0는 활성, D3hot은 절전, D3cold는 장치의 주 전원이 차단된 깊은 절전입니다. **Runtime D3**는 GPU가 유휴 상태일 때 자동 절전을 허용하는 NVIDIA 드라이버 기능입니다. [Linux PCI 전원 관리](https://docs.kernel.org/power/pci.html)와 [NVIDIA Runtime D3 안내](https://download.nvidia.com/XFree86/Linux-x86_64/570.124.04/README/dynamicpowermanagement.html)를 참고하세요.

활성 상태에서는 `nvidia-smi`로 온도, 사용률, VRAM, 전력, 클럭, 팬 속도와 성능 상태를 조회합니다. 상세 화면에서 약 2초마다 갱신하고 `--status`에서는 한 번만 조회합니다. 절전 상태에서는 조회를 건너뜁니다. 측정할 수 없는 값은 `—`로 표시합니다.

## eGPU PCIe ASPM 및 오류 확인

**A**를 누르면 감지한 NVIDIA GPU의 PCI 주소와 해당 링크의 절전 설정이 나옵니다. 시스템 전체 ASPM 정책은 변경하지 않습니다. 같은 링크를 쓰는 GPU와 HDMI 오디오 등에는 함께 영향을 줄 수 있습니다. D3cold 허용 여부는 조회만 합니다.

1. **R**로 기준을 잡고 평소 작업을 일정 시간 실행합니다. 상위 포트의 AER 누적 오류 옆에 기준 이후 증가량이 표시됩니다. R은 커널 카운터를 지우지 않습니다.
2. ↑↓로 L1 등 원하는 항목을 고르고 Enter를 누릅니다. 주소와 변경 방향을 확인한 뒤 **Y**로 승인하거나 Esc로 취소합니다. 커널이 제공하는 링크별 속성만 쓸 수 있습니다. 조회 불가는 꺼짐을 의미하지 않습니다. 읽기 전용 환경에서는 변경을 차단합니다.
3. 적용 직후 상태를 다시 읽습니다. 변경이 확인되면 기준을 갱신합니다. 같은 작업을 같은 시간 동안 반복하고 증가량을 비교하세요. 교정 가능한 오류가 줄어도 ASPM이 원인이라고 단정할 수 없습니다.

```text
  PCIe ASPM  /  eGPU  0000:01:00.0
  D3cold 허용  꺼짐
    ASPM L1         켜짐
    ASPM L1.1       조회 불가
    ASPM L1.2       조회 불가
    ASPM L0s        조회 불가
  ────────────────────────────────────────────────────────────
  AER  /  상위 포트  0000:00:06.0
   교정 가능                15              +0
   RxErr                    11              +0
   BadTLP                    6              +0
   비치명적                 0               +0
   치명적                   0               +0
```

위 예시는 모의 오류 수치를 사용합니다. 오류 유형별 횟수와 총 건수는 독립된 커널 카운터입니다. 유형별 값을 더해 총 건수를 계산하지 않습니다. [Linux PCIe AER 안내](https://docs.kernel.org/PCI/pcieaer-howto.html)를 참고하세요.

**복구와 제한** 변경 전에 L1 및 하위 상태를 기록하세요. L1을 끄면 L1.1과 L1.2도 해제됩니다. 되돌릴 때는 같은 메뉴에서 L1을 먼저 켜고 기존 하위 상태도 확인하세요. 커널 정책에 따라 켜기 요청이 반영되지 않을 수 있습니다. 앱은 재부팅 후 설정을 강제로 유지하지 않습니다. 자세한 동작은 [Linux ASPM 구현](https://github.com/torvalds/linux/blob/master/drivers/pci/pcie/aspm.c)을 참고하세요.

변경 시 `sudo` 인증 후 `/sys/bus/pci/devices/<PCI 주소>/link/` 아래의 `l1_aspm`, `l1_1_aspm`, `l1_2_aspm`, `l0s_aspm` 중 선택한 파일 하나에만 값을 씁니다. 부팅 옵션, AER 보고, CLKPM과 다른 PCIe 링크의 설정은 변경하지 않습니다.

## Mind 1 BIOS 및 EC 업데이트

**실제 기기에서 펌웨어 기록까지 검증하지 않았습니다.** USB 준비는 모의 파일로 테스트했습니다. 앱은 제조사 서명을 검증하지 않습니다. [제조사 주의사항](https://dl.khadas.com/products/mind-series/bios/bios-ec-update-guide-for-khadas-mind-en.pdf)을 먼저 확인하세요.

**F**를 누르면 시스템 BIOS와 EC(내장 컨트롤러)의 설치 버전이 표시됩니다. `--status`로도 설치 버전을 확인할 수 있습니다. 공식 파일 조회와 USB 준비는 Khadas Mind의 `Mind-K1014-PCB` 보드에서 지원합니다.

1. ↑↓로 BIOS 또는 EC를 선택하고 Enter를 누릅니다. 앱이 Khadas의 [BIOS 목록](https://dl.khadas.com/products/mind-series/bios/mind-1/) 또는 [EC 목록](https://dl.khadas.com/products/mind-series/ec/mind-1/)을 조회합니다. 버전의 각 부분을 숫자로 비교하므로 1.02와 1.2는 같습니다.
2. 더 새 버전이 있으면 빈 FAT32 USB(8GB 이상) 한 개를 파일 관리자에서 열어 마운트하고 다시 Enter를 누릅니다. 앱은 `lsblk`로 확인한 `/media/`, `/run/media/`, `/mnt/` 아래의 쓰기 가능한 USB만 사용합니다.
3. 파일명과 USB 경로를 확인하고 **Y**를 누릅니다. 앱이 공식 HTTPS 주소에서 ZIP을 받아 EFI 부팅 파일과 업데이트 스크립트를 확인하고 복사한 파일을 다시 읽어 대조합니다. USB를 포맷하거나 기존 파일을 덮어쓰지 않습니다. 준비에 실패한 USB로 부팅하지 마세요.
4. **중요 자료를 백업하고 외부 전원을 연결하세요.** 준비 완료 후 재부팅할 때 F7로 USB를 선택합니다. 실제 펌웨어 기록은 [BIOS 공식 안내](https://dl.khadas.com/products/mind-series/bios/mind-1/how-to-update-bios-from-usb-drive-en.pdf) 또는 [EC 공식 안내](https://dl.khadas.com/products/mind-series/ec/mind-1/how-to-update-ec-from-usb-drive-en.pdf)에 따라 진행하세요. 기록 중에는 전원을 끄지 마세요. 완료 후 `mind --status`로 설치 버전을 확인하세요.

## 상시 서비스 운영

기본값은 **꺼짐**입니다. 외부 전원이 연결된 상태에서 S를 누르고 Y로 승인하면 sudo를 통해 `/etc/systemd/system/mind-awake.service`를 설치하고 부팅 시 자동 시작합니다. 약 3초 뒤 화면에 **작동 중**이 표시되는지 확인하세요. TUI나 SSH를 종료해도 서비스가 유지됩니다. S를 다시 선택하고 Y로 승인하면 즉시 중지하고 자동 시작을 해제합니다. 유닛 파일은 남습니다.

이 서비스는 `/sys/class/power_supply/ADP1/online`을 읽습니다. 외부 전원이 들어오면 systemd-logind의 유휴 동작, 절전 및 최대 절전 요청과 절전 키 처리를 억제합니다. 일반 종료나 재부팅은 차단하지 않습니다. 전원이 분리되면 약 0.5초 이내에 잠금 해제를 시도하고, 전원이 돌아오면 다시 잠급니다. 배터리 사용 중에는 운영체제와 장치의 기존 전원 정책이 적용됩니다. 별도로 절전이나 종료를 요청하지 않습니다.

정전 시 무중단 운전이나 안전 종료를 보장하지 않습니다. 내장 배터리의 설계 용량은 약 5.4Wh입니다. 장시간 정전에 대비하려면 UPS와 저전력 종료 정책을 별도로 준비하세요. 펌웨어 동작이나 관리자 강제 절전은 이 잠금을 우회할 수 있습니다. Mind Graphics를 분리하기 전에는 먼저 시스템을 종료하세요.

### 상태 확인과 복구

```bash
systemctl status mind-awake.service --no-pager
systemd-inhibit --list --no-pager
journalctl -b -u mind-awake.service -u systemd-logind -u systemd-suspend.service --no-pager
```

외부 전원 연결 중에는 잠금 목록에 `mind-awake`가 있어야 합니다. 앱에서 해제할 수 없으면 아래 명령으로 서비스를 해제할 수 있습니다.

```bash
sudo systemctl disable --now mind-awake.service
```

## 프로젝트 구성과 테스트

- `mind`는 실행 파일입니다.
- `mind_control/locales/`는 언어별 번역 파일을 담습니다.
- `mind_control/`에 화면, 센서, 입력 처리와 서비스 관리 코드가 있습니다.
- `systemd/`에 절전 방지 서비스 원본이 있습니다.
- `tests/`에서 가상 센서와 전원 분리 및 연결 상황을 테스트합니다.

```bash
python3 -m unittest discover -s tests -v
```

## 라이선스 / License

이 프로젝트의 코드, 문서와 번역은 [MIT 라이선스](LICENSE)로 배포됩니다. 상업적 사용과 수정, 재배포가 가능하며, 소프트웨어의 사본이나 상당 부분을 배포할 때는 저작권 및 허가 고지를 함께 포함해야 합니다. [안전 및 책임 고지](DISCLAIMER.md)는 MIT 라이선스에 별도의 이용 제한을 추가하지 않습니다.

The original code, documentation and translations are available under the [MIT License](LICENSE). Keep the copyright and permission notices in copies or substantial portions. The [safety notice](DISCLAIMER.md#english) adds no licensing restrictions.

제조사 펌웨어, 드라이버, 외부 도구는 이 저장소에 포함되지 않으며 각 제공자의 조건을 따릅니다. Third-party firmware, drivers and system tools remain subject to their respective terms and are not bundled here.
