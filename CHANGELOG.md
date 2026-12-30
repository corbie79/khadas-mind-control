# Release notes

## v0.1

First public release of Khadas Mind Control, an unofficial Ubuntu terminal dashboard tested on the **first-generation Khadas Mind (Mind 1, Intel Core i7-1360P)**.

- Monitor CPU temperature, utilization, clock speed, battery and AC power.
- Select CPU power profiles, toggle Turbo Boost and keep the system awake on AC power.
- View 60-second NVIDIA eGPU temperature and utilization charts, PCIe link details and GPU power states.
- Adjust supported per-link ASPM settings and compare PCIe error counts against a baseline.
- Check installed BIOS and EC versions and prepare update media for the Mind 1 K1014 board.
- Choose from 12 interface languages and save your preference.

**Testing and limitations.** All 37 automated tests passed. USB preparation was tested with simulated files. Flashing BIOS or EC firmware on physical hardware has not been verified. The app does not verify manufacturer signatures.

Read the [setup instructions](README.md#quick-start) and [safety notice](DISCLAIMER.md#english) before changing power settings or preparing firmware media.
