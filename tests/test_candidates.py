from dataclasses import replace
import json
import unittest

from knowledge_semantics import Definition, Evidence, Ref
from llm_wiki_core import RECIPE, Task, assemble, generate

A, B = (Ref("sensor", key, "2") for key in ("a", "b"))
DATA = "测量\r\n🌿".encode()
EA, EB = (Evidence.extract(ref, DATA, 0, len(DATA)) for ref in (A, B))
BASE = Ref("summary", "may", "1")
TERM = Definition(Ref("biology", "plant", "2"), "counts", ("living",))
T = Task("trial", "总结", (EA, EB), (TERM,), BASE, "night")
X, Y = T.sources()


def entry(i, *sources):
    return dict(id=str(i), text="气温🌿\r\n5°", sources=sources)


def reply(*claims, **fields):
    return json.dumps(dict(dict(contract=RECIPE, title="标题", claims=claims, gaps="缺六月"),
                           **fields), ensure_ascii=False)


class Candidates(unittest.TestCase):
    def test_replay_and_reverse_lookup(self):
        prompts = []
        def port(prompt):
            prompts.append(prompt)
            return reply(entry(1, Y), entry(2, X, Y))
        result = generate(T, port)
        self.assertEqual(len(prompts), 1)
        packet = json.loads(prompts[0].split("\nDATA_JSON\n")[1])
        self.assertEqual(packet["evidence"][Y]["source"]["key"], "b")
        self.assertEqual(packet["definitions"][0]["conditions"], ["living"])
        self.assertEqual(result, assemble(T, reply(entry(1, Y), entry(2, X, Y))))
        self.assertEqual(result.base, BASE)
        self.assertEqual(result.body, "气温🌿\r\n5°\n\n气温🌿\r\n5°")
        first, last = result.fragments
        self.assertNotEqual(first.claim.ref, last.claim.ref)
        self.assertEqual(first.claim.evidence, (EB,))
        self.assertEqual(last.claim.evidence, (EA, EB))
        self.assertEqual(last.start, first.end + 2)
        for part in result.fragments:
            self.assertEqual(result.body.encode()[part.start:part.end], part.claim.text.encode())
            for key, e in zip(part.sources, part.claim.evidence, strict=True):
                self.assertEqual(packet["evidence"][key]["quote"].encode(), DATA)
                self.assertEqual(packet["evidence"][key]["source"]["key"], e.source.key)

    def test_binding(self):
        for kw in (dict(key="other"), dict(goal="another"), dict(context="day"),
                   dict(base=None), dict(definitions=()), dict(evidence=(EB, EA)),
                   dict(evidence=(replace(EA, source=replace(A, version="3")), EB))):
            with self.assertRaises(ValueError):
                assemble(replace(T, **kw), reply(entry(1, X)))

    def test_strict_output(self):
        for invalid in (reply(entry(1, X), entry(1, Y)), reply(entry(1, X, X)),
                        reply(entry(1)), reply(entry(1, 1)), reply(entry(1, "unseen")),
                        reply(entry(1, X), extra=""), reply(entry(1, Y), contract="other"),
                        reply(entry(1, X), title="\x00"), reply(entry(1, X), gaps="a"*4097),
                        reply(gaps=" "), reply(claims={}), reply({"id":"a"}),
                        '{"title":"one",' + reply()[1:], "["*2000 + "]"*2000):
            with self.subTest(value=invalid[:32]), self.assertRaises(ValueError):
                assemble(T, invalid)
        self.assertEqual(assemble(T, reply()).fragments, ())

    def test_capacity(self):
        items = [entry(i, X) for i in range(16)]
        self.assertEqual(len(assemble(T, reply(*items)).fragments), 16)
        for invalid in (reply(*items, entry(17, X)), reply(*items[:-1], entry(16, X, Y)),
                        reply(*items, title="a"*513), reply(*items)+" "*65536):
            with self.assertRaises(ValueError):
                assemble(T, invalid)
        for n in (8192, 8193):
            e = Evidence.extract(A, b"a"*n, 0, n)
            if n == 8192:
                Task("bounded", "ok", (e,))
            else:
                with self.assertRaises(ValueError):
                    Task("overflow", "no", (e,))
        with self.assertRaises(ValueError):
            replace(T, context="\n"*32768)
        with self.assertRaises(ValueError):
            replace(T, definitions=(TERM, TERM))

    def test_call_failure_does_not_retry(self):
        calls = []
        def fail(prompt):
            calls.append(prompt)
            raise TimeoutError
        with self.assertRaises(TimeoutError):
            generate(T, fail)
        self.assertEqual(calls, [T.prompt()])
