from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
from runpy import run_path
import unittest

from knowledge_semantics import Ref, check_sources


ROOT = Path(__file__).resolve().parents[1]


def review_examples():
    """Run this guide's top-level examples separately, even under -O."""
    path = ROOT / "docs" / "EVIDENCE_REVIEW.md"
    text = path.read_text(encoding="utf-8")
    fences = re.compile(r"^ {0,3}<!--.*?(?:-->|\Z)|^(`{3,}|~{3,})([^\n]*)\n(.*?)^\1[ \t]*$",
                        re.MULTILINE | re.DOTALL)
    for match in fences.finditer(text):
        if match[2] == "python":
            line = text.count("\n", 0, match.start(3))
            namespace = {"__name__": "__main__"}
            exec(compile("\n" * line + match[3], str(path), "exec", optimize=0), namespace)
            yield namespace


class Distribution(unittest.TestCase):
    def test_quickstart(self):
        for name in ("examples/notes.py", "docs/FRAGMENTS_V1.md"):
            self.assertTrue((ROOT / name).is_file(), name)
        with redirect_stdout(StringIO()) as output:
            example = run_path(str(ROOT / "examples/notes.py"), run_name="__main__")
        self.assertEqual(output.getvalue().strip(), "Open in May. June unknown.")
        self.assertEqual(example["with_hint"].task_digest, example["updated"].fingerprint)
        self.assertNotEqual(example["with_hint"].task_digest, example["candidate"].task_digest)

    def test_review_examples(self):
        survey, reuse, old, update, appended = review_examples()
        tasks = (survey["task"], reuse["task"], old["snapshot"], update["initial"],
                 update["alone"], update["both"], appended["task"])
        # Exclude deliberate corrupt-copy controls. Independently check the originals.
        items = tuple(item for task in tasks for item in task.evidence)
        # Reuse across tasks is legal. Only this consistency check takes distinct excerpts.
        check_sources(tuple(dict.fromkeys(items)))
        originals = {
            Ref("survey", "A", "1"): "样地甲五月开花。",
            Ref("survey", "B", "1"): "样地甲五月采样。",
            Ref("survey", "C", "1"): "样地甲五月未开花。",
            Ref("record", "A", "1"): "五月开花。\n" * 2,
            Ref("record", "B", "1"): "五月开花。\n" * 2,
            Ref("record", "May", "1"): "\ufeff\r\n五月开花。",
            Ref("note", "A", "1"): "五月开花。",
        }
        self.assertEqual({item.source for item in items}, originals.keys())
        for item in items:
            item.verify(item.source, originals[item.source].encode())
        self.assertEqual([(e.source.key, e.start, e.end) for e in reuse["task"].evidence],
                         [("A", 0, 16), ("A", 16, 32), ("B", 0, 16), ("B", 16, 32)])
        self.assertNotIn(update["base"], appended["versions"])
        v1, v2, v3 = (Ref("report", "monthly", str(i)) for i in range(1, 4))
        keys = appended["original"].fragments[0].sources
        self.assertEqual(appended["placements"], {
            v2: (v1, (17, 32), keys),
            v3: (v2, (34, 49), keys),
        })
