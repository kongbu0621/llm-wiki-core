from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from runpy import run_path
import unittest


class Distribution(unittest.TestCase):
    def test_quickstart(self):
        root = Path(__file__).resolve().parents[1]
        for name in ("examples/notes.py", "docs/FRAGMENTS_V1.md"):
            self.assertTrue((root / name).is_file(), name)
        with redirect_stdout(StringIO()) as output:
            run_path(str(root / "examples/notes.py"), run_name="__main__")
        self.assertEqual(output.getvalue().strip(), "Open in May. June unknown.")
