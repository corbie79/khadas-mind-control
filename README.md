# Khadas Mind Control

An unofficial Ubuntu terminal dashboard for the first-generation Khadas Mind. Monitor the CPU, battery and NVIDIA eGPU, adjust power settings, track PCIe errors and prepare a USB drive for BIOS or EC updates.

**Version 0.1 was tested on a first-generation Khadas Mind (Mind 1) with an Intel Core i7-1360P.** Firmware USB preparation was tested with simulated files. Flashing the BIOS or EC on physical hardware has not been verified. See the [release notes](CHANGELOG.md).

> [!WARNING]
> **Use at your own risk.** Power settings can affect temperature and stability. Incorrect firmware can prevent the system from booting or cause data loss. Read the [safety, warranty and liability notice](DISCLAIMER.md#english) before making changes.

## Quick start

Use Python 3.10 or newer with the standard library's `curses` module and a UTF-8 terminal at least 64 columns wide and 22 rows high. Run the dashboard as a regular user. No build step or pip packages are required.

```bash
git clone https://github.com/corbie79/khadas-mind-control.git
cd khadas-mind-control
./mind --lang en --status
./mind --lang en
```

The first command after `cd` prints a read-only snapshot and exits. The second opens the dashboard. Omit `--lang en` to use your saved language or system locale.

| Feature | Requirements |
| --- | --- |
| CPU profiles and Turbo Boost | `cpupower` and support from the CPU driver |
| Keep awake on AC power | systemd, logind and the `ADP1` power input |
| Live NVIDIA GPU readings | NVIDIA driver and `nvidia-smi` |
| PCIe power controls | Per-link ASPM attributes exposed by the Linux kernel |
| Firmware USB preparation | Mind 1 board `Mind-K1014-PCB`, `lsblk`, internet access and an empty FAT32 USB drive |

## Keyboard controls

Use **↑** and **↓** to highlight an item, then press **Enter** to open it. For example, open **CPU mode**, find the current setting marked **●**, select a profile and press **Enter**. Review the prompt and press **Y** to apply the change.

| Key | Action |
| --- | --- |
| ↑ / ↓ | Move between menu items or options |
| Enter / → | Open the highlighted item on the main screen |
| Enter | Select an option, save a language or check for firmware |
| Esc / ← | Go back |
| 1 / 2 / 3 | Request Quiet, Balanced or Performance mode |
| T / S | Request a change to Turbo Boost or Keep awake |
| G | Open the eGPU charts |
| Tab | Switch between GPU charts and details |
| A | Open PCIe ASPM settings and error counters |
| R | Set a new error baseline on the ASPM screen |
| F | Open the BIOS and EC firmware screen |
| L | Open the language picker |
| Y | Confirm the displayed change or USB copy |
| N / Esc / Enter | Cancel at a confirmation prompt |
| Q | Quit |

CPU, service and ASPM changes require **Y** confirmation and use `sudo`. If authentication is needed, `sudo` prompts in the terminal. The dashboard never reads or stores your password. Press **Ctrl+C** to cancel authentication.

## Language settings

Open **Language** at the bottom of the main menu or press **L**. Choose a language with **↑** and **↓**, then press **Enter** to apply and save it. **Esc** cancels. Switching languages preserves the current menu and GPU chart history.

| Language | Code | Language | Code |
| --- | --- | --- | --- |
| Korean | `ko` | French | `fr` |
| English (US) | `en-US` or `en` | Mongolian | `mn` |
| English (UK) | `en-GB` | German | `de` |
| Japanese | `ja` | Spanish | `es` |
| Traditional Chinese (Taiwan) | `zh-TW` | Portuguese (Brazil) | `pt-BR` |
| Simplified Chinese (China) | `zh-CN` | Russian | `ru` |

Choose **Auto (system)** to follow the terminal locale. Unsupported locales fall back to Korean. On startup, the app checks `--lang`, then `MIND_LANG`, then the saved preference, then the terminal locale.

The picker saves your choice in `~/.config/mind-control/language`. If `XDG_CONFIG_HOME` is an absolute path, it replaces `~/.config`. If saving fails, the selection applies only to the current session.

```bash
./mind --lang ja
./mind --lang zh-TW --status
MIND_LANG=en-GB ./mind
```

## CPU power settings

The dashboard uses `cpupower` to apply an energy performance preference (EPP) to all CPUs. Quiet uses `power`, Balanced uses `balance_performance` and Performance uses `performance`. Quiet changes the CPU's power preference. It does not control fan speed. A reboot or another power management tool may change these settings.

## NVIDIA eGPU monitoring

Press **G** to see the last 60 seconds of GPU temperature and utilization. The dashboard samples about every two seconds, with the newest reading on the right. **Δ** shows the change since the previous sample. A rise from 20% to 35% appears as `+15 pp` (percentage points).

The temperature scale follows recent readings. Utilization stays on a 0–100% scale. A blank column means a missing reading, while a dot represents 0% utilization. Sampling continues on the **Tab** details screen. Leaving the GPU screen or putting the GPU to sleep clears the history.

<details>
<summary>Example charts in a 64-column terminal with simulated readings</summary>

```text
  NVIDIA GeForce RTX 5060 Ti                         Last 60 s
  GPU temp  57 °C       Δ -2 °C                 Min 38  Max 62
   65 │ ▄▄▄▄▃▃                                      ▁▄▄▃▃▁▁
      │ ████████▁                             ▃▃▅▅███████████▅
      │ █████████▄▄▁▁                    ▁▁▄▇▇████████████████
      │ █████████████▇▇▄▄▁         ▁▁▄▄▇▇█████████████████████
   35 │ ████████████████████▇▇▅▅▄▄▇███████████████████████████
  ────────────────────────────────────────────────────────────
  GPU usage  35 %       Δ -14 pp                 Min 3  Max 87
  100 │          ▃▃                                 ▁▂▂
      │       ▁▁███▇▇▃▃                         ▂▂▆▆███▆▆
      │     ▆▆█████████▅▅                   ▂▂▇▇███████████▄▄
      │ ▂▂▇▇█████████████▄▁▁               ▅█████████████████▆
    0 │ ████████████████████▇▇▅▅▂▂▁▂▂▄▄▅▅█████████████████████
        ──────────────────────────────────────────────────────
        60s ago                 30s ago                    Now
```

</details>

The dashboard uses the first NVIDIA graphics device it finds on the PCI bus. Press **Tab** from the charts or run `./mind --status` to check the model, PCIe link, driver, video BIOS and power settings. The status command samples once.

| PCI power state | Meaning |
| --- | --- |
| D0 | The device is active. |
| D3hot | The device is in a low-power state. |
| D3cold | Main power to the device is off. |

**Runtime D3** is the NVIDIA driver's policy for letting an idle GPU sleep. The **PCI power** field shows its current state. See [Linux PCI power management](https://docs.kernel.org/power/pci.html) and [NVIDIA Runtime D3](https://download.nvidia.com/XFree86/Linux-x86_64/570.124.04/README/dynamicpowermanagement.html).

When the GPU is awake, `nvidia-smi` supplies temperature, utilization, VRAM usage, power, clock speeds, fan speed and performance state. The app skips these queries when the GPU is asleep or its power state is unknown. Unavailable readings appear as `—`.

## PCIe power management and errors

Press **A** to inspect Active State Power Management (ASPM) for the detected NVIDIA GPU link. Check the PCI address before making changes. Other functions on the same link, such as HDMI audio, may also be affected. The D3cold permission is read-only.

### Compare error counts

1. Record the current L1, L1.1 and L1.2 settings. Press **R** to set a baseline, then run your usual workload for a fixed interval. The Advanced Error Reporting (AER) panel shows upstream port totals and increases since the baseline. **R** leaves the kernel counters intact.
2. Highlight an option such as **L1** and press **Enter**. Check the address and proposed change. Press **Y** to confirm or **Esc** to cancel. **Unavailable** means the app cannot read the setting. Read-only settings cannot be changed.
3. The app reads the setting back and resets the baseline after a verified change. Repeat the same workload for the same interval and compare the increases. Fewer correctable errors alone cannot establish that ASPM caused them.

```text
  PCIe ASPM  /  eGPU  0000:01:00.0
  D3cold allowed  Off

    ASPM L1         On
    ASPM L1.1       Unavailable
    ASPM L1.2       Unavailable
    ASPM L0s        Unavailable
  Turning off L1 also disables L1.1 and L1.2.

  AER  /  Upstream port  0000:00:06.0
   Correctable              15              +0
   RxErr                    11              +0
   BadTLP                   6               +0
   Non-fatal                0               +0
   Fatal                    0               +0
  Total errors / increase since baseline
```

These example counts are simulated. The kernel tracks totals and individual error types separately. Adding up individual counts may give a different result from the total. See the [Linux PCIe AER guide](https://docs.kernel.org/PCI/pcieaer-howto.html).

### Restore the previous settings

Disabling L1 also turns off L1.1 and L1.2. To restore a previously enabled configuration, enable L1 first, then check and restore its substates. Kernel policy may prevent a requested state from taking effect. The app does not reapply these changes after reboot.

Each confirmed change writes to one file under `/sys/bus/pci/devices/<PCI-address>/link/` using `sudo`. The possible files are `l1_aspm`, `l1_1_aspm`, `l1_2_aspm` and `l0s_aspm`. The system-wide ASPM policy, boot options, AER reporting, CLKPM and other links remain unchanged. See the [Linux ASPM implementation](https://github.com/torvalds/linux/blob/master/drivers/pci/pcie/aspm.c).

## Mind 1 BIOS and EC updates

Press **F** or run `./mind --status` to view the installed BIOS and embedded controller (EC) versions. The app supports release lookup and USB preparation for the Khadas Mind `Mind-K1014-PCB` board.

> [!WARNING]
> The app prepares a bootable USB drive. Flashing happens separately after reboot. The app does not verify manufacturer signatures. Read [Khadas's update precautions](https://dl.khadas.com/products/mind-series/bios/bios-ec-update-guide-for-khadas-mind-en.pdf) before proceeding.

1. Select **BIOS** or **EC** and press **Enter**. The app checks the official [BIOS directory](https://dl.khadas.com/products/mind-series/bios/mind-1/) or [EC directory](https://dl.khadas.com/products/mind-series/ec/mind-1/). Version components are compared numerically, so `1.02` and `1.2` are equivalent.
2. If a newer version is available, mount one empty FAT32 USB drive of at least 8 GB using your file manager. Press **Enter** again if prompted. The app checks for a writable USB volume under `/media/`, `/run/media/` or `/mnt/` using `lsblk`.
3. Verify the filename and USB path, then press **Y**. The app downloads the ZIP from Khadas over HTTPS, checks the EFI boot files and update script, copies the files and reads them back for comparison. It leaves existing files intact and does not format the drive. **If preparation fails, do not boot from that drive.**
4. **Back up important data and connect AC power.** After successful preparation, reboot and press **F7** to select the USB drive. Follow the official [BIOS instructions](https://dl.khadas.com/products/mind-series/bios/mind-1/how-to-update-bios-from-usb-drive-en.pdf) or [EC instructions](https://dl.khadas.com/products/mind-series/ec/mind-1/how-to-update-ec-from-usb-drive-en.pdf). Keep power connected throughout flashing. Afterward, check the installed version with `./mind --status`.

## Keep awake on AC power

The service is **off by default**. With AC power connected, press **S** and confirm with **Y** to install `/etc/systemd/system/mind-awake.service`, start it and enable it at boot. After about three seconds, check for **Active · AC power**. The service stays active after you close the dashboard or disconnect SSH.

Press **S** and confirm with **Y** again to stop the service and disable automatic startup. The unit file stays in place.

The service watches `/sys/class/power_supply/ADP1/online`. On AC power, it uses a systemd-logind inhibitor to block idle actions, suspend, hibernation and sleep-key handling. Normal shutdown and reboot remain available. When AC power is removed, the service attempts to release the inhibitor within about half a second. It reacquires the inhibitor when AC power returns. On battery, the usual power policies apply. The service does not initiate sleep or shutdown.

The built-in battery has a design capacity of about 5.4 Wh. The service cannot guarantee continuous operation or a safe shutdown during an outage. Consider a UPS and a low-battery shutdown policy for longer outages. Firmware or forced sleep can override the inhibitor. Shut down before disconnecting Mind Graphics.

### Check or disable the service

```bash
systemctl status mind-awake.service --no-pager
systemd-inhibit --list --no-pager
journalctl -b -u mind-awake.service -u systemd-logind -u systemd-suspend.service --no-pager
```

Look for `mind-awake` in the inhibitor list while connected to AC power. If you cannot disable it from the dashboard, run the following command.

```bash
sudo systemctl disable --now mind-awake.service
```

## Development and tests

- `mind` launches the dashboard.
- `mind_control/` contains the interface, hardware monitoring, power controls and firmware tools.
- `mind_control/locales/` contains translation files.
- `systemd/` contains the keep-awake service unit.
- `tests/` covers simulated hardware, keyboard controls, power transitions, firmware preparation and localization.

Run the test suite from the repository root as a regular user.

```bash
python3 -m unittest discover -s tests -v
```

## License

The original code, documentation and translations are available under the [MIT License](LICENSE). Keep the copyright and permission notices in copies or substantial portions. The [safety notice](DISCLAIMER.md#english) adds no licensing restrictions.

Third-party firmware, drivers and system tools remain subject to their respective terms and are not bundled here.
