from dataclasses import asdict, replace
from hashlib import sha256
import json
import unittest
from unittest.mock import Mock

from knowledge_semantics import Definition, Evidence, Ref
from llm_wiki_core import RECIPE, Task, assemble, generate, replay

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
    def test_selection_order_and_exact_v1_replay(self):
        raw = "甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳".encode()
        excerpts = tuple(Evidence.extract(A, raw, i, i+3) for i in range(0, len(raw), 3))
        for size in range(1, 17):
            with self.subTest(size=size):
                selected = excerpts[:size][::-1]
                task = replace(T, evidence=selected)
                prompts = []

                def model(prompt):
                    prompts.append(prompt)
                    data = json.loads(prompt.split("\nDATA_JSON\n", 1)[1])
                    return reply(*(entry(i, key) for i, key in enumerate(data["evidence"])))

                result = generate(task, model)
                prompt, = prompts
                self.assertEqual(tuple(f.claim.evidence[0] for f in result.fragments), selected)
                head, payload = prompt.split("\nDATA_JSON\n", 1)
                previous = head + "\nDATA_JSON\n" + json.dumps(
                    json.loads(payload), sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                if size == 10:
                    # From the 0.1.0a1 wheel at e292b37, before the ordering fix.
                    self.assertEqual(sha256(previous.encode()).hexdigest(),
                                     "890d3cdb3e26ebe35ce6454d2ccf0b068be13462137b93b3106e8330d6ddc32e")
                self.assertEqual(previous == prompt, size < 10)
                for wire in (previous, prompt):
                    self.assertTrue(task.matches_prompt(wire))
                    self.assertFalse(task.matches_prompt(wire + " "))
                    self.assertFalse(replace(task, context="day").matches_prompt(wire))

    def test_exact_utf8_limits_including_json_escapes(self):
        excerpts = tuple(Evidence.extract(Ref("note", str(i), "1"), b"a"*8000, 0, 8000)
                         for i in range(5))
        task = Task("id", "goal", excerpts)
        room = 65536 - len(task.prompt().encode())
        full = replace(task, context="🌱\n" + "x"*(room - 6))
        self.assertEqual(len(full.prompt().encode()), 65536)
        with self.assertRaises(ValueError):
            replace(full, context=full.context + "x")
        text = reply(entry(1, X))
        exact = text + " "*(65536 - len(text.encode()))
        self.assertEqual(assemble(T, exact).body, entry(1, X)["text"])
        with self.assertRaises(ValueError):
            assemble(T, exact + " ")

    def test_conflicting_excerpts_never_reach_model(self):
        calls = []
        with self.assertRaises(ValueError):
            task = replace(T, evidence=(EA, replace(EB, quote="测量\r\n🌸")))
            generate(task, calls.append)
        self.assertEqual(calls, [])

    def test_response_identity_uses_original_bytes(self):
        raw = reply(entry(1, X))
        first = assemble(T, raw)
        second = assemble(T, raw + "\n")
        self.assertEqual(first.body, second.body)
        self.assertEqual(first.task_digest, second.task_digest)
        self.assertNotEqual(first.fragments[0].claim.ref, second.fragments[0].claim.ref)
        for candidate, text in ((first, raw), (second, raw + "\n")):
            self.assertEqual(candidate.response_digest, sha256(text.encode()).hexdigest())
            self.assertEqual(candidate.fragments[0].claim.definitions, (TERM,))

    def test_v1_claim_identity_survives_replay(self):
        # Frozen digest of fixture T from the 0.1.0a1 wheel.
        task_digest = "6bc7c8bebc601ccc8f5751650b83de30ddf7d6a8d7304b76d4fce5c7d77c3448"
        labels = (" 论:十🌱 ", "论:十🌱")
        raw = reply(entry(labels[0], X), entry(labels[1], Y), gaps="")
        escaped = json.dumps(json.loads(raw), ensure_ascii=True)
        for text in (raw, escaped):
            with self.subTest(escaped=text == escaped):
                digest = sha256(text.encode()).hexdigest()
                expected = tuple(Ref("wiki-claim", task_digest, digest + ":" + label)
                                 for label in labels)
                current = assemble(T, text)
                saved = replay(T, text, expected_digest=digest)
                self.assertFalse(saved.missing_text)
                self.assertEqual(saved.candidate, current)
                self.assertEqual(current.task_digest, task_digest)
                self.assertEqual(tuple(part.claim.ref for part in current.fragments), expected)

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

    def test_reverse_citations_across_versions_and_repeated_claims(self):
        newer = replace(A, version="3")
        originals = {A: "旧：甲\r\n".encode(), newer: "新：乙🌱\r\n".encode()}
        start = len("旧：".encode())
        old, new = (Evidence.extract(ref, raw, start, len(raw) - 2)
                    for ref, raw in originals.items())
        task = replace(T, evidence=(old, new))
        x, y = task.sources()
        raw = reply(entry(1, y, x), entry(2, x))
        result = assemble(task, raw)
        first, second = result.fragments
        self.assertEqual(first.sources, (y, x))
        self.assertEqual(first.claim.evidence, (new, old))
        self.assertEqual(second.sources, (x,))
        self.assertEqual(second.claim.evidence, (old,))
        self.assertEqual(first.claim.text, second.claim.text)
        self.assertEqual(second.start, first.end + 2)
        for part in result.fragments:
            for key, evidence in zip(part.sources, part.claim.evidence, strict=True):
                ref = {x: A, y: newer}[key]
                evidence.verify(ref, originals[ref])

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

    def test_required_reply_text_cannot_be_just_bom_and_separators(self):
        blank = " \ufeff\u0085\n\ufeff\u001c"
        for raw in (reply(gaps=blank), reply(entry(1, X), title=blank),
                    reply(dict(entry(1, X), id=blank)),
                    reply(entry(1, X), dict(entry(2, Y), text=blank))):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                assemble(T, raw)
            record = replay(T, raw, expected_digest=sha256(raw.encode()).hexdigest())
            self.assertTrue(record.missing_text)
            self.assertEqual(record.candidate.gaps, json.loads(raw)["gaps"])
        self.assertEqual(record.candidate.body, entry(1, X)["text"] + "\n\n" + blank)
        text = blank + "甲" + blank
        raw = reply(dict(entry(1, X), id=text, text=text), title=text, gaps="")
        result = generate(T, lambda prompt: raw)
        self.assertEqual((result.title, result.body), (text, text))
        self.assertEqual(result.fragments[0].end, len(text.encode()))
        self.assertEqual(assemble(T, reply(gaps=text)).gaps, text)

    def test_recorded_reply_still_requires_digest_structure_and_source_binding(self):
        raw = reply(entry(1, X, Y))
        digest = sha256(raw.encode()).hexdigest()
        record = replay(T, raw, expected_digest=digest)
        self.assertFalse(record.missing_text)
        self.assertEqual(record.candidate, assemble(T, raw))
        for text in (raw + "\n", reply(entry(1, X, Y), title="\ufeff")):
            with self.assertRaises(ValueError):
                replay(T, text, expected_digest=digest)
        for invalid in (reply(gaps=" "), reply(entry(1, X, X), title="\ufeff"),
                        reply(entry(1, "unseen"), title="\ufeff"), '{"title":"a",' + raw[1:]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                replay(T, invalid, expected_digest=sha256(invalid.encode()).hexdigest())
        with self.assertRaises(ValueError):
            replay(replace(T, key="different"), raw, expected_digest=digest)

    def test_blank_line_cannot_be_the_evidence_for_a_claim(self):
        raw = "\ufeff\r\n温度为十度。".encode()
        blank, fact = (Evidence.extract(A, raw, start, end)
                       for start, end in ((0, 5), (5, len(raw))))
        task = replace(T, evidence=(blank, fact))
        x, y = task.sources()
        calls = []
        with self.assertRaises(ValueError):
            generate(task, calls.append)
        self.assertEqual(calls, [])
        for ids in ((x,), (y, x), (x, y)):
            text = reply(entry(1, *ids), entry(2, y))
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                assemble(task, text)
            record = replay(task, text, expected_digest=sha256(text.encode()).hexdigest())
            self.assertTrue(record.missing_text)
            for part in record.candidate.fragments:
                for evidence in part.claim.evidence:
                    evidence.verify(A, raw)
        # An issued request can still finish with a valid second-line citation.
        text = reply(entry(1, y))
        self.assertEqual(assemble(task, text).fragments[0].claim.evidence, (fact,))
        whole = replace(task, evidence=(Evidence.extract(A, raw, 0, len(raw)),))
        self.assertIn("\\r\\n温度为十度。", whole.prompt())

    def test_missing_task_text_preserves_only_the_recorded_result(self):
        for field in ("goal", "key"):
            task = replace(T, **{field: " \ufeff\n"})
            with self.assertRaises(ValueError):
                task.prompt()
            raw = reply(entry(1, next(iter(task.sources()))))
            with self.assertRaises(ValueError):
                assemble(task, raw)
            self.assertTrue(replay(task, raw, expected_digest=sha256(raw.encode()).hexdigest()).missing_text)

    def test_required_text_is_checked_across_the_whole_reply(self):
        items = [entry(i, X) for i in range(16)]
        for field in ("id", "text"):
            for i in (0, 7, 15):
                claims = items.copy()
                claims[i] = dict(items[i], **{field: "\ufeff\r\n"})
                raw = reply(*claims, gaps="")
                with self.subTest(field=field, i=i), self.assertRaises(ValueError):
                    assemble(T, raw)
                record = replay(T, raw, expected_digest=sha256(raw.encode()).hexdigest())
                self.assertTrue(record.missing_text)
                self.assertEqual(record.candidate.body, "\n\n".join(c["text"] for c in claims))
                self.assertEqual(len(record.candidate.fragments), 16)
        for raw in (reply(*items, gaps=""), reply(gaps="证据不足")):
            record = replay(T, raw, expected_digest=sha256(raw.encode()).hexdigest())
            self.assertFalse(record.missing_text)
            self.assertEqual(record.candidate, assemble(T, raw))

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

    def test_recorded_blank_excerpt_with_both_v1_orders(self):
        raw = "\ufeff\r\n五月开花。".encode()
        ref = Ref("record", "May", "1")
        blank, fact = (Evidence.extract(ref, raw, i, j) for i, j in ((0, 5), (5, len(raw))))
        sample = "六月采样。".encode()
        rest = tuple(Evidence.extract(Ref("sample", str(i), "1"), sample, 0, len(sample))
                     for i in range(8))
        task = Task("old", "记录花期", (blank, fact, *rest), base=Ref("report", "season", "1"))
        with self.assertRaises(ValueError):
            task.prompt()

        # Reconstruct only this fixture. Check exact bytes captured from the old
        # wheels before testing matches_prompt, which must not issue a fresh prompt.
        head, marker, _ = T.prompt().partition("\nDATA_JSON\n")
        packet = asdict(task, dict_factory=lambda pairs: dict(sorted(pairs)))
        packet["evidence"] = dict(zip(task.sources(), packet["evidence"], strict=True))
        for legacy, recorded in (
            (True, "1948221086350da4a39b160d5adeaa6f2506f21c0348e1cf251d187931409a2b"),  # a1
            (False, "02eec38cb0a674ee1a0c62de203e808bd80133f671110ec046167e4996a4e602"),  # a2/a3
        ):
            with self.subTest(legacy=legacy):
                wire = head + marker + json.dumps(packet, sort_keys=legacy, ensure_ascii=False,
                                                  separators=(",", ":"))
                self.assertEqual(sha256(wire.encode()).hexdigest(), recorded)
                self.assertTrue(task.matches_prompt(wire))
                self.assertFalse(task.matches_prompt(wire + " "))
                self.assertFalse(task.matches_prompt(wire.replace("\n", "\r\n")))
                self.assertFalse(replace(task, base=None).matches_prompt(wire))

        # A third order is not a recorded v1 encoding even with the same JSON values.
        packet["evidence"] = dict(reversed(packet["evidence"].items()))
        reversed_wire = head + marker + json.dumps(packet, ensure_ascii=False, separators=(",", ":"))
        self.assertFalse(task.matches_prompt(reversed_wire))

        # Independently saved digests for a gap and a valid second-excerpt citation.
        gap = '{"contract": "wiki-fragments-v1", "title": "花期", "claims": [], "gaps": "无法确认年份。"}'
        cited = json.dumps(dict(contract=RECIPE, title="花期", gaps="", claims=[
            dict(id="item", text=fact.quote, sources=[task.fingerprint + ":2"])
        ]), ensure_ascii=False)
        for text, saved in (
            (gap, "a817bc737be133735e222c39cdd2de1a61d6d38b0cf5f94990aa4c36f43018e3"),
            (cited, "8d20aa34d642f1f52366fb034d1f296538329953375be0e8293fdf90d26339a0"),
        ):
            with self.subTest(digest=saved):
                self.assertEqual(sha256(text.encode()).hexdigest(), saved)
                result = replay(task, text, expected_digest=saved)
                self.assertFalse(result.missing_text)
                self.assertEqual(result.candidate, assemble(task, text))
                self.assertEqual(result.candidate.task_digest, task.fingerprint)
                self.assertEqual(result.candidate.base, task.base)
                self.assertEqual(result.candidate.response_digest, saved)
                if text == gap:
                    self.assertEqual(result.candidate.fragments, ())
                else:
                    part, = result.candidate.fragments
                    self.assertEqual(part.claim.evidence, (fact,))
                with self.assertRaisesRegex(ValueError, "^recorded reply digest mismatch$"):
                    replay(task, text + " ", expected_digest=saved)

    def test_first_reply_bytes_and_failures_are_not_retried(self):
        # Whitespace and JSON escapes belong to the recorded first reply.
        raw = "\t" + json.dumps(json.loads(reply(entry(1, X))), ensure_ascii=True) + "\r\n"
        port = Mock(return_value=raw)
        draft = generate(T, port)
        port.assert_called_once_with(T.prompt())
        digest = sha256(raw.encode()).hexdigest()
        self.assertEqual(draft.response_digest, digest)
        self.assertEqual(draft, replay(T, raw, expected_digest=digest).candidate)

        # A second call would hide the first failure behind a valid answer.
        for bad in ("", raw.rstrip()[:-1], reply(entry(1, "unknown")), reply(gaps="\ufeff"), raw + " " * 65536):
            with self.subTest(size=len(bad), prefix=bad[:12]):
                port = Mock(side_effect=[bad, raw])
                with self.assertRaises(ValueError) as direct:
                    assemble(T, bad)
                with self.assertRaises(type(direct.exception)) as received:
                    generate(T, port)
                port.assert_called_once_with(T.prompt())
                self.assertEqual(str(received.exception), str(direct.exception))

        failure = ValueError("no reply available")
        port = Mock(side_effect=[failure, raw])
        with self.assertRaises(ValueError) as raised:
            generate(T, port)
        port.assert_called_once_with(T.prompt())
        self.assertIs(raised.exception, failure)

    def test_same_body_with_different_claim_boundaries(self):
        # Each double LF can belong to a claim or separate two claims.
        body = "甲\n\n乙🌱\n\n甲".encode()
        pieces = (Evidence.extract(A, body, 0, 3), Evidence.extract(A, body, 5, 12),
                  Evidence.extract(B, body, 14, 17))
        task = Task("lines", "按顺序摘录", pieces)
        keys = tuple(f"{task.fingerprint}:{n}" for n in (1, 2, 3))
        layouts = (
            ((0, 17, (0, 1, 2)),),
            ((0, 3, (0,)), (5, 17, (1, 2))),
            ((0, 12, (0, 1)), (14, 17, (2,))),
            ((0, 3, (0,)), (5, 12, (1,)), (14, 17, (2,))),
        )
        replies = {}
        for layout in layouts:
            with self.subTest(layout=layout):
                rows = [dict(id=f"part:{i}", text=body[start:end].decode(),
                             sources=[keys[k] for k in indices])
                        for i, (start, end, indices) in enumerate(layout)]
                raw = reply(*rows, gaps="")
                digest = sha256(raw.encode()).hexdigest()
                replies[digest] = raw
                draft = assemble(task, raw)
                self.assertEqual(draft.body.encode(), body)
                self.assertEqual(draft.response_digest, digest)
                saved = replay(task, raw, expected_digest=digest)
                self.assertFalse(saved.missing_text)
                self.assertEqual(saved.candidate, draft)
                for part, row, (start, end, indices) in zip(draft.fragments, rows, layout, strict=True):
                    self.assertEqual((part.start, part.end), (start, end))
                    self.assertEqual(part.claim.text.encode(), body[start:end])
                    expected = Ref("wiki-claim", task.fingerprint, digest + ":" + row["id"])
                    self.assertEqual(part.claim.ref, expected)
                    self.assertEqual(part.sources, tuple(row["sources"]))
                    self.assertEqual(part.claim.evidence, tuple(pieces[k] for k in indices))
        self.assertEqual(len(replies), len(layouts))
        for digest, raw in replies.items():
            for other in replies.keys() - {digest}:
                with self.assertRaisesRegex(ValueError, "^recorded reply digest mismatch$"):
                    replay(task, raw, expected_digest=other)

    def test_unchanged_excerpt_across_source_revisions(self):
        # Same document, same byte range. Only the year outside the quote changes.
        # The last two revisions even have identical full bytes.
        v1, v2, v3 = (Ref("calendar", "plot", str(n)) for n in range(1, 4))
        later = "2025\n五月开花。".encode()
        originals = {v1: "2024\n五月开花。".encode(), v2: later, v3: later}
        selected = (v3, v1, v2)
        pieces = tuple(Evidence.extract(ref, originals[ref], 5, 20) for ref in selected)
        task = Task("years", "核对花期", pieces)
        keys = tuple(f"{task.fingerprint}:{i}" for i in (1, 2, 3))
        cited = (keys[2], keys[0], keys[1])
        raw = reply(dict(id="b", text="五月开花。", sources=cited), gaps="")
        digest = sha256(raw.encode()).hexdigest()
        port = Mock(return_value=raw)
        result = generate(task, port)
        port.assert_called_once()
        prompt, = port.call_args.args
        sent = json.loads(prompt.split("\nDATA_JSON\n", 1)[1])["evidence"]
        self.assertEqual(tuple(sent), keys)
        for key, ref in zip(keys, selected, strict=True):
            self.assertEqual(sent[key], dict(source=asdict(ref), start=5, end=20,
                                             digest=sha256(originals[ref]).hexdigest(), quote="五月开花。"))

        saved = replay(task, raw, expected_digest=digest)
        self.assertEqual(result.response_digest, digest)
        self.assertFalse(saved.missing_text)
        self.assertEqual(saved.candidate, result)
        fragment, = result.fragments
        self.assertEqual(fragment.sources, cited)
        for item, ref in zip(fragment.claim.evidence, (v2, v3, v1), strict=True):
            item.verify(ref, originals[ref])
            self.assertEqual((item.start, item.end), (5, 20))

        # Neither equal text nor an equal file digest permits swapping two versions.
        swapped = replace(task, evidence=(pieces[2], pieces[1], pieces[0]))
        self.assertFalse(swapped.matches_prompt(prompt))
        with self.assertRaisesRegex(ValueError, "^too many or unknown sources$"):
            replay(swapped, raw, expected_digest=digest)

    def test_versioned_definitions_and_conditions_survive_replay(self):
        old = Definition(Ref("rule", "bloom", "1"), "至少一朵开放", ("五月",))
        new = Definition(Ref("rule", "bloom", "2"), "至少两朵开放", ("露地", "五月"))
        data = "五月，露地样方内只有一朵花开放。".encode()
        piece = Evidence.extract(Ref("plot", "east", "1"), data, 0, len(data))
        task = Task("visit", "比较两版标准", (piece,), (new, old))
        key = task.fingerprint + ":1"
        raw = reply(dict(id="a", text="符合第一版。", sources=[key]),
                    dict(id="b", text="未达到第二版。", sources=[key]), gaps="")
        port = Mock(return_value=raw)
        result = generate(task, port)
        port.assert_called_once()
        prompt, = port.call_args.args
        self.assertTrue(task.matches_prompt(prompt))
        sent = json.loads(prompt.split("\nDATA_JSON\n", 1)[1])
        self.assertEqual(sent["definitions"], [
            dict(ref=asdict(d.ref), meaning=d.meaning, conditions=list(d.conditions)) for d in (new, old)
        ])
        self.assertEqual(sent["evidence"], {key: asdict(piece)})
        digest = sha256(raw.encode()).hexdigest()
        saved = replay(task, raw, expected_digest=digest)
        self.assertFalse(saved.missing_text)
        self.assertEqual(saved.candidate, result)
        self.assertEqual([p.claim.text for p in result.fragments], ["符合第一版。", "未达到第二版。"])
        for part in result.fragments:
            self.assertEqual(part.claim.definitions, (new, old))
            self.assertEqual(part.sources, (key,))
            self.assertEqual(part.claim.evidence, (piece,))
            self.assertCountEqual(
                [(edge.kind, edge.source) for edge in part.claim.links()],
                [("depends", new.ref), ("depends", old.ref), ("cites", piece.source)],
            )

        # A partial record can retain the same version label but lose a condition.
        partial = replace(new, conditions=("露地",))
        edited = replace(new, meaning="至少三朵开放")
        revised = replace(new, ref=replace(new.ref, version="3"))
        for definitions in ((new,), (old, new), (partial, old), (edited, old), (revised, old)):
            with self.subTest(definitions=definitions):
                changed = replace(task, definitions=definitions)
                self.assertFalse(changed.matches_prompt(prompt))
                self.assertNotIn(key, changed.sources())
                with self.assertRaisesRegex(ValueError, "^too many or unknown sources$"):
                    replay(changed, raw, expected_digest=digest)
        with self.assertRaisesRegex(ValueError, "^expected distinct versioned definitions$"):
            replace(task, definitions=(new, partial))

    def test_definition_limit_is_independent_of_excerpt_count(self):
        definitions = tuple(replace(TERM, ref=replace(TERM.ref, version=str(n))) for n in range(17))
        items = tuple(replace(EA, source=replace(A, key=str(n))) for n in range(16))
        task = replace(T, evidence=items, definitions=definitions[:16])
        sent = json.loads(task.prompt().split("\nDATA_JSON\n", 1)[1])
        self.assertEqual((len(sent["definitions"]), len(sent["evidence"])), (16, 16))
        with self.assertRaisesRegex(ValueError, "^expected distinct versioned definitions$"):
            replace(task, definitions=definitions)

    def test_header_and_gaps_bound_to_reply(self):
        title = " 六月记录🌿 "
        gaps = "\ufeff日期待核。\r\n未提供六月原件。 "
        for claims in ((), (entry(1, X), entry(2, Y))):
            with self.subTest(claims=len(claims)):
                raw = reply(*claims, title=title, gaps=gaps)
                digest = sha256(raw.encode()).hexdigest()
                saved = replay(T, raw, expected_digest=digest)
                self.assertFalse(saved.missing_text)
                draft = assemble(T, raw)
                self.assertEqual(saved.candidate, draft)
                self.assertEqual((draft.title, draft.gaps), (title, gaps))
                self.assertEqual((draft.task_digest, draft.response_digest, draft.base),
                                 (T.fingerprint, digest, BASE))
                self.assertEqual(draft.body, "\n\n".join(c["text"] for c in claims))
                self.assertEqual([part.sources for part in draft.fragments],
                                 [tuple(c["sources"]) for c in claims])
                for changed in (reply(*claims, title=title.strip(), gaps=gaps),
                                reply(*claims, title=title, gaps=gaps.replace("\r\n", "\n"))):
                    updated = assemble(T, changed)
                    self.assertEqual(updated.body, draft.body)
                    self.assertEqual(updated.response_digest, sha256(changed.encode()).hexdigest())
                    for before, after in zip(draft.fragments, updated.fragments, strict=True):
                        self.assertEqual((before.start, before.end, before.sources),
                                         (after.start, after.end, after.sources))
                        self.assertNotEqual(before.claim.ref, after.claim.ref)
                    with self.assertRaisesRegex(ValueError, "^recorded reply digest mismatch$"):
                        replay(T, changed, expected_digest=digest)

        # The title is always required. Gaps require text only without claims.
        blank = "\ufeff\r\n"
        raw = reply(title=blank, gaps=gaps)
        with self.assertRaisesRegex(ValueError, "^missing required text in task, reply or citation$"):
            assemble(T, raw)
        old = replay(T, raw, expected_digest=sha256(raw.encode()).hexdigest())
        self.assertTrue(old.missing_text)
        self.assertEqual((old.candidate.title, old.candidate.gaps), (blank, gaps))
        self.assertEqual(assemble(T, reply(entry(1, X), gaps=blank)).gaps, blank)

    def test_title_and_gaps_at_byte_limits(self):
        fields = dict(title="🌿" * 128, gaps="🌿" * 1024)
        self.assertEqual([len(fields[k].encode()) for k in ("title", "gaps")], [512, 4096])
        for claims in ((), (entry(1, X),)):
            raw = reply(*claims, **fields)
            draft = assemble(T, raw)
            self.assertEqual((draft.title, draft.gaps), (fields["title"], fields["gaps"]))
            self.assertEqual(replay(T, raw, expected_digest=sha256(raw.encode()).hexdigest()).candidate,
                             draft)
            for field, value in fields.items():
                with self.subTest(field=field, claims=len(claims)):
                    large = reply(*claims, **{**fields, field: value + "x"})
                    self.assertLess(len(large.encode()), 65536)
                    with self.assertRaisesRegex(ValueError, "^invalid or oversized UTF-8 text$"):
                        assemble(T, large)
                    with self.assertRaisesRegex(ValueError, "^invalid or oversized UTF-8 text$"):
                        replay(T, large, expected_digest=sha256(large.encode()).hexdigest())

    def test_overlapping_excerpts_keep_their_keys_and_ranges(self):
        source = Ref("log", "south", "1")
        data = "地点南坡。五月开花。六月未开花。七月未调查。".encode()
        ranges = ((0, 30), (15, 48), (15, 30), (0, 66))
        items = tuple(Evidence.extract(source, data, a, b) for a, b in ranges)
        self.assertEqual(tuple(e.quote for e in items), (
            "地点南坡。五月开花。", "五月开花。六月未开花。", "五月开花。", data.decode(),
        ))
        task = Task("season", "核对五月记录", items)
        keys = tuple(f"{task.fingerprint}:{i}" for i in range(1, 5))
        cited = (keys[1], keys[0])
        raw = reply(dict(id="may", text="五月开花。", sources=cited), title="花期", gaps="")
        port = Mock(return_value=raw)
        draft = generate(task, port)
        port.assert_called_once()
        prompt, = port.call_args.args
        sent = json.loads(prompt.split("\nDATA_JSON\n", 1)[1])["evidence"]
        self.assertEqual(tuple(sent.items()), tuple(zip(keys, map(asdict, items), strict=True)))
        self.assertEqual(task.sources(), dict(zip(keys, items, strict=True)))
        saved = replay(task, raw, expected_digest=sha256(raw.encode()).hexdigest())
        self.assertFalse(saved.missing_text)
        self.assertEqual(saved.candidate, draft)

        part, = draft.fragments
        self.assertEqual(part.sources, cited)
        self.assertEqual(part.claim.evidence, (items[1], items[0]))
        link, = part.claim.links()
        self.assertEqual((link.kind, link.source, link.target), ("cites", source, part.claim.ref))
        covered = set()
        for item in part.claim.evidence:
            item.verify(source, data)
            covered.update(range(item.start, item.end))
        # Two unused keys. Only the last sentence lies outside both citations.
        unused = [item for key, item in task.sources().items() if key not in part.sources]
        self.assertEqual([set(range(e.start, e.end)) - covered for e in unused],
                         [set(), set(range(48, 66))])
        # Even an uncited excerpt must agree with overlapping bytes of the same original.
        conflict = replace(items[2], quote="六月开花。")
        with self.assertRaisesRegex(ValueError, "^conflicting excerpts$"):
            replace(task, evidence=(items[0], items[1], conflict, items[3]))
