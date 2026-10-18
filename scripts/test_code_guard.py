import importlib.util
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load_guard():
    spec = importlib.util.spec_from_file_location(
        "slowlink_code_guard_test",
        ROOT / "plugins" / "builtin" / "code_guard.py",
    )
    module = importlib.util.module_from_spec(spec)
    assert spec is not None and spec.loader is not None
    spec.loader.exec_module(module)
    return module


class CodeGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guard = load_guard()

    def test_placeholder_and_sequence_codes_are_rejected(self):
        samples = (
            "PROJ-30-Register_xxxxxxxxxx",
            "PROJ-30-Register_aaaaaaaa",
            "PROJ-30-Register_123456",
            "PROJ-30-Register_abcdef",
            "PROJ-30-Register_abababab",
            "PROJ-30-Register_example",
            "CK??????",
            "000000",
            "INV-XXXX-XXXX",
        )
        for sample in samples:
            with self.subTest(sample=sample):
                self.assertTrue(self.guard.fake_code_reason(sample))

    def test_real_codes_and_guess_codes_are_allowed(self):
        samples = (
            "PROJ-30-Register_HBLeB9jZ0d",
            "SAKURA-Whitelist_HBLeB9jZ0d",
            "Cc-register-TwPaGelK-uSvj-eWY-uEhZA",
            "XYING-30-Register_sTUL**Vuvb",
            "Wlao-30-Register_数字bGOG数字KGE3",
            "ABC123",
        )
        for sample in samples:
            with self.subTest(sample=sample):
                self.assertEqual(self.guard.fake_code_reason(sample), "")


if __name__ == "__main__":
    unittest.main()
