from contextlib import redirect_stdout
from dataclasses import replace
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import re
from runpy import run_path
import unittest
from unittest.mock import call, patch

from knowledge_semantics import Ref, check_sources
from llm_wiki_core import Task, assemble, generate, replay


ROOT = Path(__file__).resolve().parents[1]


def review_examples():
    """Run this guide's top-level examples separately, even under -O."""
    path = ROOT / "docs" / "EVIDENCE_REVIEW.md"
    lines = path.read_text(encoding="utf-8").split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if line.lstrip().startswith("<!--"):
            while "-->" not in lines[i - 1] and i < len(lines):
                i += 1
            continue
        # The guide uses only standalone anchors as HTML. A raw block such
        # as <pre> can turn the following fences into ordinary text.
        if line.lstrip().startswith("<") and not re.fullmatch(r'<a id="[\w-]+"></a>', line):
            raise AssertionError(f"Unexpected HTML block at {path}:{i}")
        match = re.fullmatch(r"( {0,3})(`{3,}|~{3,})(.*)", line)
        if not match:
            continue
        indent, fence, info = match.groups()
        close = re.compile(r" {0,3}" + fence + fence[0] + r"*[ \t]*")
        start = i
        while i < len(lines) and not close.fullmatch(lines[i]):
            i += 1
        if i == len(lines):
            raise AssertionError(f"Unclosed code fence at {path}:{start}")
        if info.strip() == "python":
            code = "\n".join(lines[start:i])
            if indent:
                code = re.sub(r"^ {0,%d}" % len(indent), "", code, flags=re.MULTILINE)
            namespace = {"__name__": "__main__"}
            exec(compile("\n" * start + code, str(path), "exec", optimize=0), namespace)
            yield namespace
        i += 1


class Distribution(unittest.TestCase):
    def test_quickstart(self):
        for name in ("examples/notes.py", "docs/FRAGMENTS_V1.md"):
            self.assertTrue((ROOT / name).is_file(), name)
        with (
            redirect_stdout(StringIO()) as output,
            patch("llm_wiki_core.generate", wraps=generate) as generated,
            patch("llm_wiki_core.assemble", wraps=assemble) as assembled,
        ):
            example = run_path(str(ROOT / "examples/notes.py"), run_name="__main__")
        self.assertEqual(output.getvalue().strip(), "Open in May. June unknown.")
        task = example["task"]
        piece, = task.evidence
        piece.verify(Ref("notes", "a", "1"), b"Open in May.")
        self.assertEqual((piece.start, piece.end, task.context), (0, 12, ""))
        self.assertEqual(task, Task("sample", "Opening season?", (piece,)))
        expected = replace(task, context="A visitor expects the site to open in June.")
        self.assertEqual(example["updated"], expected)
        self.assertEqual(example["rejected"], ["context", *task.sources()])
        self.assertEqual(example["with_hint"].task_digest, example["updated"].fingerprint)
        self.assertNotEqual(example["with_hint"].task_digest, example["candidate"].task_digest)

        port = example["recorded_reply"]
        self.assertEqual(generated.call_args_list, [call(task, port), call(expected, port)])
        exchanges = example["exchanges"]
        self.assertEqual(len(exchanges), 2)
        for (request, draft), (prompt, raw) in zip(
                ((task, example["candidate"]), (expected, example["with_hint"])), exchanges, strict=True):
            self.assertEqual(prompt, request.prompt())
            self.assertEqual(json.loads(raw), dict(
                contract="wiki-fragments-v1", title="Reading notes", gaps="June unknown.",
                claims=[dict(id="a", text="Open in May.", sources=list(request.sources()))]))
            digest = sha256(raw.encode()).hexdigest()
            self.assertEqual(draft.response_digest, digest)
            saved = replay(request, raw, expected_digest=digest)
            self.assertFalse(saved.missing_text)
            self.assertEqual(saved.candidate, draft)

        # A different task or an extra bad citation can cause the very same rejection.
        for key, attempt in zip(example["rejected"], assembled.call_args_list[-2:], strict=True):
            target, raw = attempt.args
            self.assertEqual(target, expected)
            changed = json.loads(exchanges[1][1])
            changed["claims"][0]["sources"] = [key]
            self.assertEqual(json.loads(raw), changed)

    def test_review_examples(self):
        examples = list(review_examples())
        self.assertEqual(len(examples), 5, "Expected five independent Python examples")
        survey, reuse, old, update, appended = examples
        tasks = (survey["task"], survey["other"], reuse["task"], old["snapshot"], update["initial"],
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

        # An original can be present elsewhere in the guide but absent from this request.
        a, b, c = survey["task"].evidence
        for key, item in zip("ABC", (a, b, c), strict=True):
            ref = Ref("survey", key, "1")
            self.assertEqual((item.source, item.start, item.end), (ref, 0, len(originals[ref].encode())))
        self.assertEqual(survey["other"], replace(survey["task"], key="two", evidence=(a, b)))
        self.assertEqual(update["initial"], Task("first", "核对同期花期。", (a, c)))
        alone = Task("update", update["initial"].goal, (c,), base=Ref("report", "spring", "1"))
        self.assertEqual(update["alone"], alone)
        self.assertEqual(update["both"], replace(alone, evidence=(a, c)))

        blank, line = old["snapshot"].sources()
        self.assertEqual(old["flags"], {
            (line,): False, (blank,): True, (blank, line): True, (line, blank): True,
        })
        self.assertEqual([(e.source.key, e.start, e.end) for e in reuse["task"].evidence],
                         [("A", 0, 16), ("A", 16, 32), ("B", 0, 16), ("B", 16, 32)])
        self.assertNotIn(update["base"], appended["versions"])
        v1, v2, v3 = (Ref("report", "monthly", str(i)) for i in range(1, 4))
        # Check the stored versions, including the original prefix and any trailing bytes.
        original = originals[Ref("note", "A", "1")].encode()
        self.assertEqual(appended["versions"], {
            v1: original,
            v2: b"\n\n".join([original] * 2),
            v3: b"\n\n".join([original] * 3),
        })
        keys = appended["original"].fragments[0].sources
        self.assertEqual(appended["placements"], {
            v2: (v1, (17, 32), keys),
            v3: (v2, (34, 49), keys),
        })
