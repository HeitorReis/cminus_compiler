from pathlib import Path
import tempfile
import unittest

from operating_system.build import DEFAULT_SOURCES, build_image
from operating_system.verify import verify


class AcceptanceTests(unittest.TestCase):
    def test_compiled_tasks_services_and_persistent_files(self):
        with tempfile.TemporaryDirectory(prefix="microos-pipeline-") as directory:
            output = Path(directory)
            build_image(DEFAULT_SOURCES, output)
            result = verify(output / "manifest.json")
            self.assertEqual(result["status"], "PASS")
            self.assertTrue(result["peers_progressed_while_input_blocked"])
            self.assertEqual(result["voluntary_yields"], [0, 1] * 4)
            self.assertEqual(result["exit_codes"], [0] * 4)


if __name__ == "__main__":
    unittest.main()
