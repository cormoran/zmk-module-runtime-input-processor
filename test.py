import os
import platform
import shutil
import subprocess
import unittest
from pathlib import Path

from dataclasses import dataclass

THIS_DIR = Path(__file__).parent.resolve()

def run_west(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["west", *args],
        capture_output=True,
        text=True,
        cwd=THIS_DIR,
    )

@dataclass
class NotFound:
    text: str

class WestCommandsTests(unittest.TestCase):
    BUILD_DIR: Path

    @classmethod
    def setUpClass(cls):
        cls.BUILD_DIR = THIS_DIR / "build"

    @unittest.skipUnless(platform.system() == "Linux", "zmk-test is only supported on Linux")
    def test_zmk_test(self):
        tests_build = self.BUILD_DIR / "tests"
        shutil.rmtree(tests_build, ignore_errors=True)

        result = run_west(["zmk-test", "tests", "-m", ".", "-d", str(self.BUILD_DIR)])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS: studio", result.stdout,  result.stdout + result.stderr)

    def test_zmk_build(self):
        artifacts_and_expected_config: dict[str, list[str | NotFound]] = {
            "my_awesome_keyboard_with_custom_rpc_support": [
                "CONFIG_MY_AWESOME_KEYBOARD_SPECIAL_FEATURE=y",
                "CONFIG_ZMK_STUDIO=y",
                "CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR=y",
                "CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_STUDIO_RPC=y",
            ],
            "my_awesome_keyboard_without_custom_rpc_support": [
                "CONFIG_MY_AWESOME_KEYBOARD_SPECIAL_FEATURE=y",
                "# CONFIG_ZMK_STUDIO is not set",
                "CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR=y",
                NotFound("CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_STUDIO_RPC"),
            ],
            # Hardware-free Renode testing artifact (see README.md's
            # "Hardware-free Renode testing" section): built with the
            # renode-studio-uart snippet supplied by this module instead of
            # the real USB-carried
            # studio-rpc-usb-uart snippet. Verify the snippet's Kconfig
            # actually took effect -- the Renode-only transport enabled, the
            # real USB-gated one and USB itself disabled.
            "renode_smoke_test": [
                "CONFIG_ZMK_STUDIO=y",
                "CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR=y",
                "CONFIG_ZMK_RUNTIME_INPUT_PROCESSOR_STUDIO_RPC=y",
                "CONFIG_ZMK_RENODE_STUDIO_UART_TRANSPORT=y",
                "# CONFIG_ZMK_STUDIO_TRANSPORT_UART is not set",
                "# CONFIG_ZMK_USB is not set",
            ],
        }

        for artifact in artifacts_and_expected_config.keys():
            shutil.rmtree(self.BUILD_DIR / artifact, ignore_errors=True)

        result = run_west([
            "zmk-build",
            "tests/zmk-config/config",
            "-d",
            str(self.BUILD_DIR),
            "-m",
            "tests/zmk-config",
            ".",
            "--extra-module-auto-discovery",
            "zmk-config",
            "current",
            "-q",
        ])
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

        for artifact, entries in artifacts_and_expected_config.items():
            self.check_processor_ram(artifact)
            config_path = self.BUILD_DIR / artifact / "zephyr" / ".config"
            self.assertTrue(config_path.exists(), f"{artifact} .config is missing")
            config_text = config_path.read_text()
            for entry in entries:
                if isinstance(entry, NotFound):
                    if entry.text in config_text:
                        self.fail(f"{entry.text} found in {config_path} for {artifact}, but it should not be present")
                else:
                    if entry not in config_text:
                        self.fail(f"{entry} not found in {config_path} for {artifact}")
            self.assertTrue((config_path.parent / "zmk.uf2").exists(), f"{artifact} zmk.uf2 is missing in {config_path.parent}")

    def check_processor_ram(self, artifact: str):
        # Budget processor instances separately from unrelated firmware changes.
        build = self.BUILD_DIR / artifact
        cache = (build / "CMakeCache.txt").read_text().splitlines()
        nm = next(line.split("=", 1)[1] for line in cache if line.startswith("CMAKE_NM:"))
        symbols = subprocess.check_output(
            [nm, "-S", "--radix=d", str(build / "zephyr" / "zmk.elf")], text=True
        )
        sizes = []
        for line in symbols.splitlines():
            fields = line.split()
            if len(fields) == 4 and fields[-1].startswith("runtime_data_"):
                sizes.append(int(fields[1]))
        self.assertEqual(len(sizes), 3, f"{artifact} should include three input processors")
        budget = 2688
        report = (
            f"- `{artifact}` processor RAM {sum(sizes):,} B total, "
            f"{max(sizes):,} B largest instance / {budget:,} B budget"
        )
        print(report)
        if summary := os.getenv("GITHUB_STEP_SUMMARY"):
            with open(summary, "a") as output:
                print(report, file=output)
        self.assertLessEqual(max(sizes), budget, artifact)


if __name__ == "__main__":
    unittest.main()
