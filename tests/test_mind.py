import configparser
from pathlib import Path
import shlex
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mind_control import guard
from mind_control.hardware import GPU, Monitor, command_for, gpu_metrics, usage, EPP
from mind_control.app import Menu, choose
from mind_control.display import gpu_values, sensor_values, width


class MindTest(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def test_usage(self):
        self.assertEqual(usage((300, 100), (400, 175)), 25)
        self.assertIsNone(usage((300, 100), (300, 100)))

    def test_missing(self):
        s = Monitor(self.root, self.root).sample()
        self.assertIsNone(s.temp)
        self.assertIsNone(s.turbo)
        self.assertIsNone(s.ac)
        self.assertIsNone(s.gpu)
        for kind in ("epp", "turbo", "guard"):
            menu = Menu(kind)
            self.assertTrue(menu.open(s, None))
            self.assertIsNone(menu.option)
        for i in range(5):
            self.assertIsNone(choose(i, s, None)[0])

    def test_sensors_and_choices(self):
        self.write("class/hwmon/hwmon2/name", "coretemp")
        self.write("class/hwmon/hwmon2/temp3_label", "Package id 0")
        self.write("class/hwmon/hwmon2/temp3_input", "50200")
        self.write("class/power_supply/ADP1/type", "Mains")
        ac = self.write("class/power_supply/ADP1/online", "1")
        self.write("devices/system/cpu/intel_pstate/no_turbo", "0")
        for i in range(2):
            p = f"devices/system/cpu/cpufreq/policy{i}/"
            self.write(p + "energy_performance_available_preferences", "power balance_performance performance")
            self.write(p + "scaling_cur_freq", str((i + 1) * 1000000))
            self.write(p + EPP, "balance_performance")
        m = Monitor(self.root, self.root)
        s = m.sample()
        self.assertEqual((s.temp, s.ghz, s.ac, s.turbo), (50.2, 1.5, True, True))
        self.assertIsNone(choose(1, s, False)[0])
        self.assertEqual(choose(0, s, False)[0][:2], ("epp", "power"))
        self.assertEqual(choose(3, s, False)[0][:2], ("turbo", False))
        self.assertEqual(choose(4, s, False)[0][:2], ("guard", True))
        ac.write_text("0")
        self.write(p + EPP, "power")
        s = m.sample()
        self.assertIs(s.ac, False)
        self.assertEqual(s.epp, "mixed")

    def test_commands(self):
        self.assertEqual(command_for("turbo", False)[-2:], ["-t", "0"])
        self.assertEqual(command_for("epp", "power")[-2:], ["-e", "power"])
        with self.assertRaises(ValueError):
            command_for("epp", "unrecognized")

    def test_gpu_detection(self):
        monitor = Monitor(self.root, self.root)
        for address, vendor, device_class in (
            ("0000:00:02.0", "0x8086", "0x030000"),
            ("0000:01:00.1", "0x10de", "0x040300"),
        ):
            self.write(f"bus/pci/devices/{address}/vendor", vendor)
            self.write(f"bus/pci/devices/{address}/class", device_class)
        self.assertIsNone(monitor.sample().gpu)

        pci = "bus/pci/devices/0000:01:00.0/"
        self.write(pci + "vendor", "0x10de")
        self.write(pci + "class", "0x030200")
        self.write(pci + "device", "0x2d04")
        self.write(pci + "power_state", "D3cold")
        gpu = monitor.sample().gpu
        self.assertEqual(gpu.model, "NVIDIA 0x2d04")
        self.assertEqual(gpu.driver, "")
        self.assertEqual(gpu.power_state, "D3cold")

        self.write(pci + "uevent", "DRIVER=nvidia\nPCI_CLASS=30200")
        self.write(pci + "power/control", "auto")
        self.write(pci + "power/runtime_status", "suspended")
        self.write("module/nvidia/version", "620.85.02")
        info = "driver/nvidia/gpus/0000:01:00.0/"
        self.write(info + "information", "Model:\t NVIDIA GeForce RTX 5060 Ti\n")
        self.write(info + "power", "Runtime D3 status:   Enabled (fine-grained)\n")
        gpu = monitor.sample().gpu
        self.assertEqual(gpu.model, "NVIDIA GeForce RTX 5060 Ti")
        self.assertEqual(gpu.driver, "nvidia 620.85.02")
        self.assertEqual((gpu.control, gpu.runtime), ("auto", "suspended"))
        self.assertIn(("Runtime D3", "Enabled (fine-grained)"), gpu_values(gpu))

    def test_korean(self):
        self.assertEqual(width("절전 방지"), 9)

    @patch("mind_control.hardware.subprocess.run")
    def test_gpu_sensors(self, run):
        gpu = GPU("RTX", "0000:01:00.0", "nvidia", "D3cold", "on", "active", "")
        self.assertFalse(gpu_metrics(gpu)[0])
        run.assert_not_called()
        gpu.power_state = "D0"
        run.return_value.returncode = 0
        run.return_value.stdout = "50, 0, 321, 8192, 12.34, 180.00, 260, 405, [N/A], P8\n"
        data, error = gpu_metrics(gpu)
        self.assertFalse(error)
        self.assertIn("--id=0000:01:00.0", run.call_args.args[0])
        rows = dict(sensor_values(data))
        self.assertEqual(rows["GPU 사용률"], "0 %")
        self.assertEqual(rows["VRAM 사용/전체"], "321 MiB / 8192 MiB")
        self.assertEqual(rows["팬 속도"], "—")
        self.assertEqual(rows["성능 상태"], "P8")
        run.return_value.returncode = 9
        self.assertTrue(gpu_metrics(gpu)[1])
        run.side_effect = subprocess.TimeoutExpired("nvidia-smi", 2)
        self.assertFalse(gpu_metrics(gpu)[0])

    def test_service_simulated_power(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(guard.SOURCE)
        command = shlex.split(config["Service"]["ExecStart"])
        self.assertEqual(command[:2], ["/bin/sh", "-c"])
        self.assertEqual(config["Service"]["Restart"], "always")
        self.assertEqual(config["Install"]["WantedBy"], "multi-user.target")
        subprocess.run(["/bin/sh", "-n", "-c", command[2]], check=True)
        script = command[2].replace(str(guard.AC), str(self.root / "online"))
        # Simulate battery at startup, AC arrival, then unplug inside the lock.
        fake = self.write("inhibit", """#!/bin/sh
grep -qx 1 online || exit 42
echo "$@" > lock
shift 4
exec "$@"
""")
        fake.chmod(0o755)
        sleep = self.write("sleep", """#!/bin/sh
if test -e lock; then echo 0 > online; else echo 1 > online; fi
""")
        sleep.chmod(0o755)
        self.write("online", "0")
        script = script.replace("/usr/bin/systemd-inhibit", str(fake))
        subprocess.run(["/bin/sh", "-c", script], cwd=self.root, timeout=3, check=True,
                       env={"PATH": f"{self.root}:/usr/bin"})
        self.assertIn("--what=idle:sleep:handle-suspend-key:handle-hibernate-key",
                      (self.root / "lock").read_text())
        self.assertEqual((self.root / "online").read_text().strip(), "0")

    def test_foreign_unit_untouched(self):
        ac = self.write("online", "1")
        other = self.write("unit", "unrelated")
        with patch.object(guard, "AC", ac), patch.object(guard, "TARGET", other), patch.object(subprocess, "run") as run:
            with self.assertRaises(RuntimeError):
                guard.change(True)
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
