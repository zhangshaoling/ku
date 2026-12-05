"""Run the Bagua standard library with both frontends and compare module bytes."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

COMPILER, LIBRARY, TESTS = (Path(value).resolve() for value in sys.argv[1:4])


class BaguaLibrary(unittest.TestCase):
    def test_both_frontends_and_native_tests(self):
        self.assertTrue(LIBRARY.is_file(), "Bagua standard library is missing")
        with tempfile.TemporaryDirectory(prefix="ku-bagua-") as temporary:
            directory = Path(temporary)
            shutil.copyfile(LIBRARY, directory / "bagua.ku")
            shutil.copyfile(TESTS, directory / "bagua_tests.ku")
            for name in ["bagua.ku", "bagua_tests.ku"]:
                outputs = []
                for recovery in [False, True]:
                    with self.subTest(source=name, recovery=recovery):
                        output = directory / f"{name}-{recovery}.dao"
                        options = ["--recovery"] if recovery else []
                        result = subprocess.run([str(COMPILER), *options, str(directory / name), str(output)],
                                                capture_output=True, text=True, encoding="utf-8", timeout=60)
                        self.assertEqual(result.returncode, 0, result.stderr)
                        outputs.append(output.read_bytes())
                        if name == "bagua_tests.ku":
                            result = subprocess.run([str(COMPILER), *options, "--test", str(directory / name)],
                                                    capture_output=True, text=True, encoding="utf-8", timeout=60)
                            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                            self.assertIn("7 passed, 0 failed, 7 total", result.stdout)
                self.assertEqual(len(outputs), 2)
                self.assertEqual(outputs[0], outputs[1], name)
                self.assertEqual(outputs[0][4:8], b"\x03\x00\x0b\x00")


if __name__ == "__main__":
    unittest.main(argv=[sys.argv[0]])
