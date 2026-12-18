# 从候选稿反查原始证据

2026-12-18 · 设计说明，供评审。当前[片段协议](FRAGMENTS_V1.md)负责组织输入、组装候选和重放。本文的逐项语义判断与要求覆盖检查属于候选设计，不向 `wiki-fragments-v1` 增加字段，不自动调用模型。

## 哪些材料给过，哪些真正被引用

一份花期报告用到三条记录。A 说样地甲五月开花，B 只说五月采样，C 说样地甲五月未开花。三段都未写年份。只有另有依据确认观测对象、年份和范围相同，才能认定 A 和 C 互相矛盾。同样的句子可能引错记录，也可能正确引用一份材料但遗漏相反的那份。

**同一份原件的几个版本引用同一句话时，怎样区分？** 例如第一行写年份，第二行都写“五月开花。”。第 1 版写 2024，第 2 版改为 2025，第 3 版与第 2 版全文相同。只选第二行时，三版引文与区间完全相同，第 2、3 版连全文摘要也相同。要按实际提示中的键逐一核对版本，再按回复的引用顺序回查对应原件。只凭第二行不能确定年份，全文摘要也不能补上没有给出的第一行。[跨版本回归](../tests/test_candidates.py)按第 3、1、2 版选入，按第 2、3、1 版引用。

以下例子只需本库及其已声明依赖。可按[安装与示例](../README.md#quickstart)设置路径。五段示例各自独立运行，不产生模型请求。请用默认模式运行以保留断言。也可在源码或解压的源码包中运行[分发测试](../tests/test_distribution.py)，测试会在各优化级别保留示例断言。

字母只在各自的材料集合内编号。观测 `survey/A/1`、两行记录 `record/A/1` 和单句笔记 `note/A/1` 是三份原件。反查时同时核对命名空间、标识、版本和整份原件的摘要。同一原件的不同选段共用该摘要。

```python
import json
from hashlib import sha256
from llm_wiki_core import RECIPE, Task, assemble, replay
from knowledge_semantics import Evidence, Ref

def piece(name, line):
    data = line.encode()
    return Evidence.extract(Ref("survey", name, "1"), data, 0, len(data))

a = piece("A", "样地甲五月开花。")
b = piece("B", "样地甲五月采样。")
c = piece("C", "样地甲五月未开花。")

def write(task, cited):
    reply = dict(contract=RECIPE, title="花期", gaps="", claims=[
        dict(id="item", text=a.quote, sources=[cited])
    ])
    return assemble(task, json.dumps(reply, ensure_ascii=False))

task = Task("three", "核对花期并列出分歧。", (a, b, c))
ka, kb, kc = task.sources()
one, two = write(task, ka), write(task, kb)
assert one.body == two.body
assert one.body == a.quote
assert one.fragments[0].claim.evidence == (a,)
assert two.fragments[0].claim.evidence == (b,)
cited = {key for part in one.fragments for key in part.sources}
assert set(task.sources()) - cited == {kb, kc}
other = Task("two", task.goal, (a, b))
try:
    write(other, ka)
except ValueError as error:
    assert str(error) == "too many or unknown sources"
else:
    raise AssertionError("accepted an evidence key from a different task")

# 同一句话在不同位置出现，来源可能不同。
raw = json.dumps(dict(contract=RECIPE, title="花期", gaps="", claims=[
    dict(id="first", text=a.quote, sources=[ka]),
    dict(id="second", text=a.quote, sources=[kb]),
]), ensure_ascii=False)
draft = assemble(task, raw)
left, right = draft.fragments
assert draft.body == a.quote + "\n\n" + a.quote
assert (left.start, left.end, right.start, right.end) == (0, 24, 26, 50)
assert left.sources == (ka,) and right.sources == (kb,)
body = draft.body.encode()
for part in draft.fragments:
    assert body[part.start:part.end] == a.quote.encode()
assert set(task.sources()) - set(left.sources) == {kb, kc}
assert set(task.sources()) - set(left.sources + right.sources) == {kc}

# 此处模拟保留首答摘要。实际使用时由调用方取回原记录。
digest = sha256(raw.encode()).hexdigest()
assert draft.response_digest == digest
assert replay(task, raw, expected_digest=digest).candidate == draft
try:
    replay(task, raw + " ", expected_digest=digest)
except ValueError as error:
    assert str(error) == "recorded reply digest mismatch"
else:
    raise AssertionError("replayed changed reply")

# 保持任务名和已引的 A、B 不动，只改未引的 C。
replacement = piece("C", "样地甲六月开花。")
assert replacement.source == c.source and replacement.digest != c.digest
for items in ((a, b), (a, b, replacement)):
    changed = Task(task.key, task.goal, items)
    assert tuple(changed.sources().values())[:2] == (a, b)
    assert changed.fingerprint != task.fingerprint
    assert not changed.matches_prompt(task.prompt())
    assert set(changed.sources()).isdisjoint(task.sources())
    try:
        replay(changed, raw, expected_digest=digest)
    except ValueError as error:
        assert str(error) == "too many or unknown sources"
    else:
        raise AssertionError("replayed original citations against changed inputs")

# 两个不同的任务可以给出字节完全一致的缺口说明。
empty = json.dumps(dict(contract=RECIPE, title="花期", claims=[],
                        gaps="无法确认年份。"), ensure_ascii=False)
expected = sha256(empty.encode()).hexdigest()
first = replay(task, empty, expected_digest=expected)
second = replay(other, empty, expected_digest=expected)
assert not first.missing_text and not second.missing_text
for result, source_task in ((first, task), (second, other)):
    assert result.candidate.task_digest == source_task.fingerprint
    assert result.candidate.response_digest == expected
    assert result.candidate.gaps == "无法确认年份。"
    assert result.candidate.body == "" and result.candidate.fragments == ()
assert first.candidate.response_digest == second.candidate.response_digest
assert first.candidate.task_digest != second.candidate.task_digest
assert not other.matches_prompt(task.prompt())
# 反向对照，前面的 raw 含有绑定原任务的证据键。
try:
    replay(other, raw, expected_digest=digest)
except ValueError as error:
    assert str(error) == "too many or unknown sources"
else:
    raise AssertionError("accepted a cited reply from another task")

# 调用方使用了更长的前文，片段内坐标不变，合成后的坐标会变。
base, current = "前文", "前文🌱\r\n"
def append_to(prefix):
    return (prefix + "\n\n").encode() + body

old_start = len(append_to(base)) - len(body)
start = len((current + "\n\n").encode())
final = append_to(current)
assert append_to(base) == "前文\n\n".encode() + body
assert final == "前文🌱\r\n\n\n".encode() + body
assert (old_start, start) == (8, 14)
assert final[old_start:old_start + len(body)] != body
assert final[start:] == body
for part in draft.fragments:
    assert final[start + part.start:start + part.end] == part.claim.text.encode()
assert left.sources != right.sources

# 模拟历史记录，正文相同，但旧标题只有字节序标记。
legacy = json.loads(raw)
legacy["title"] = "\ufeff"
recorded = json.dumps(legacy, ensure_ascii=False)
recorded_sha = sha256(recorded.encode()).hexdigest()
prior = replay(task, recorded, expected_digest=recorded_sha)
assert prior.missing_text and prior.candidate.body == draft.body
try:
    assemble(task, recorded)
except ValueError as error:
    assert str(error) == "missing required text in task, reply or citation"
else:
    raise AssertionError("accepted historical missing text as a new reply")
```

前三次尝试中，两次成功组装只确认输入结构和证据键有效。B 没有证明五月开花。C 没有被第一份稿件引用，但仍在原任务内。第三次使用另一任务的键，即使两份任务中 A 的字节完全相同，也不能跨任务引用。

同一句话出现两次的候选中，第一处文字引 A，第二处引 B。查第一处要能找到“只在别处引用的 B”和“全稿未引的 C”。用整稿已引集合筛选会丢掉 B，用正文第一次匹配会把第二处也指向 A。给原回复增加一个空格，语义和解析结果未变，原始字节已变，按旧摘要重放必须失败。

<a id="reuse"></a>

## 同一个键能不能再用

按结论检查重复，按全稿累计引用次数。两条结论即使文字完全相同，也各自保留标识、正文位置和引用顺序。下例两份记录各有两行同文。第一条引 A 的第二行、第一行和 B 的第一行，第二条再次引 A 的第一行。共用四次，涉及三个键。B 的第二行仍未引用。

```python
import json
from hashlib import sha256
from knowledge_semantics import Evidence, Ref
from llm_wiki_core import RECIPE, Task, assemble, replay

data = "五月开花。\n".encode() * 2
items = tuple(Evidence.extract(Ref("record", name, "1"), data, i, i + 16)
              for name in ("A", "B") for i in (0, 16))
task = Task("flowers", "核对花期。", items)
a1, a2, b1, b2 = task.sources()

def check(rows, reason=None):
    claims = [dict(id=str(i), text="五月开花。", sources=row) for i, row in enumerate(rows)]
    raw = json.dumps(dict(contract=RECIPE, title="花期", claims=claims, gaps=""))
    digest = sha256(raw.encode()).hexdigest()
    results = []
    for read in (lambda: assemble(task, raw),
                 lambda: replay(task, raw, expected_digest=digest).candidate):
        try:
            draft = read()
        except ValueError as exc:
            assert reason is not None and str(exc) == reason, exc
        else:
            assert reason is None
            assert [list(p.sources) for p in draft.fragments] == rows
            assert [p.claim.evidence for p in draft.fragments] == [
                tuple(task.sources()[key] for key in row) for row in rows]
            results.append(draft)
    return results

assembled, replayed = check([[a2, a1, b1], [a1]])
assert assembled == replayed
uses = [[(e.source.key, e.start, e.end) for e in part.claim.evidence]
        for part in assembled.fragments]
assert uses == [[("A", 16, 32), ("A", 0, 16), ("B", 0, 16)], [("A", 0, 16)]]
check([[a2, a1, a2], [a1]], "duplicate item")
sixteen = [[a2, a1] for _ in range(8)]
full, historical = check(sixteen)
assert full == historical and sum(len(p.sources) for p in full.fragments) == 16
seventeen = sixteen[:-1] + [sixteen[-1] + [b1]]
assert sum(map(len, seventeen)) == 17
known = task.sources()
assert all(len(set(row)) == len(row) and set(row) <= known.keys() for row in seventeen)
assert seventeen[-1][-1] == b1 and b1 not in {key for row in sixteen for key in row}
check(seventeen, "too many or unknown sources")
```

最后两例都有八条结论。先确认十六次引用可以通过，再只给最后一条增加一个此前未用的有效键 `b1`。未知键和超限会产生同一个错误，因此先核对键和次数，再判断拒绝原因。重放仍要检查结构，准确的回复摘要不能让无效引用通过。实际重放要取原记录中的摘要。用输入键和已引键的集合差找出未引用的键。统计引用次数时，逐条累加回复中列出的键。

**反向复核。** 从四个键中有放回地选一至三个，按顺序得到 84 个列表。按有序对取两个列表（可相同），组成两条结论的引用传给上面的 `check`。仅当某个列表内部有重复才预期 `duplicate item`。源码和安装包各核对 7,056 对，组装与重放各接受 1,600 对、拒绝 5,456 对。这样能检出跨结论误去重和同一结论内只查相邻重复两种错误。

## 没有引用某个键，它的文字就一定没被引用吗

[重叠选段示例](../tests/test_candidates.py)直接给一个 `Task` 提供了同一原件同一版本的四个不同选段。原文为“地点南坡。五月开花。六月未开花。七月未调查。”按 UTF-8 字节计，四个区间依次为 `[0,30)`、`[15,48)`、`[15,30)` 和 `[0,66)`。回复写“五月开花。”，先引第 2 段，再引第 1 段。

- 第 3 段“五月开花。”没有被单独引用，但它的全部字节都在两条引文中。
- 第 4 段是全文，也没有被单独引用。两条引文合起来覆盖 `[0,48)`，只有 `[48,66)` 的“七月未调查。”在引文之外。
- 这条主张有两次引用，都指向同一个来源版本，所以 `claim.links()` 只有一条 `cites` 关系。回查两处原文要保留 `fragment.sources` 和 `fragment.claim.evidence` 的配对与次序。

核对字节覆盖时，按原件身份和版本分组。先检查同组的全文摘要是否一致，用独立取得的原件核对各选段。再在组内分别合并已选区间和已引区间，从前者减去后者。不要把不同版本或不同原件的坐标混在一起。相同文字出现在别处时仍按各自的位置核对。覆盖了哪些字节、是否回答了问题、是否有独立来源印证，要分别判断。

<a id="blank-range"></a>

## 旧快照里有空行，哪些回复还能用

设旧请求把文件开头的 U+FEFF 和 CRLF 独立编作第一个键。调用方先用 `snapshot.matches_prompt(原始提示)` 核对同一调用记录中的提示原文。新版 `snapshot.prompt()` 会拒绝这个空段，不能拿它重新生成旧提示。保留原始提示中的键序、换行和转义，任何字节变化都要重新核查。[历史兼容测试](../tests/test_candidates.py)用旧版留下的摘要固定十段请求的两种有效顺序。

下面直接构造两段快照，用固定回复模拟不同的引用选择。这里的摘要只用于演示回放，实际回放须取独立保留的摘要。

```python
import json
from hashlib import sha256
from knowledge_semantics import Evidence, Ref
from llm_wiki_core import RECIPE, Task, assemble, generate, replay

raw = "\ufeff\r\n五月开花。".encode()
source = Ref("record", "May", "1")
parts = tuple(Evidence.extract(source, raw, i, j) for i, j in ((0, 5), (5, len(raw))))
snapshot = Task("old", "记录花期", parts)
blank, line = snapshot.sources()
assert [(e.start, e.end, e.quote) for e in snapshot.evidence] == [
    (0, 5, "\ufeff\r\n"), (5, len(raw), "五月开花。")
]

def unexpected_call(prompt):
    raise AssertionError("sent a new request with an empty excerpt")

try:
    generate(snapshot, unexpected_call)
except ValueError as error:
    assert str(error) == "missing task identifier, goal or excerpt text"
else:
    raise AssertionError("accepted an empty excerpt before generation")

flags = {}
for keys in ([line], [blank], [blank, line], [line, blank]):
    answer = json.dumps(dict(contract=RECIPE, title="花期", gaps="", claims=[
        dict(id="item", text="五月开花。", sources=keys)
    ]), ensure_ascii=False)
    digest = sha256(answer.encode()).hexdigest()
    prior = replay(snapshot, answer, expected_digest=digest)
    flags[tuple(keys)] = prior.missing_text
    assert prior.missing_text == (blank in keys)
    fragment, = prior.candidate.fragments
    assert fragment.sources == tuple(keys)
    assert fragment.claim.evidence == tuple(snapshot.sources()[k] for k in keys)
    if blank not in keys:
        assert assemble(snapshot, answer) == prior.candidate
        assert fragment.claim.evidence[0].start == 5
        continue
    try:
        assemble(snapshot, answer)
    except ValueError as error:
        assert str(error) == "missing required text in task, reply or citation"
    else:
        raise AssertionError("accepted a citation without text")
```

发起新请求检查全部选段。核对旧请求收到的回复时，检查实际引用的键。只引第二段可以组装，混引时无论顺序如何都不能用有效段掩盖空行。历史回放保留两者及原顺序，缺字时仅供检查。不能删除第一段后将第二段重新编为第一段，也不能把通过文字检查解释成花期已经证实。详见[片段协议](FRAGMENTS_V1.md)。

**复核范围。** 用 Python 3.12 中 `chr(i).isspace()` 为真的全部 29 个字符，分别放在 U+FEFF 前后，替换示例的五字节前缀，按实际长度重新切段。源码与隔离安装各核对 58 份快照。新请求均在调用前拒绝。每份按示例四种顺序与组合回放，232 份中仅引第二段的 58 份能组装，其余 174 份带缺字标记。给每份原回复末尾加一个空格后保留原摘要，232 次均拒绝回放。这个判据只检查空白和 U+FEFF，无法判断其余字符是否可读或有意义。

<a id="uncited-input"></a>

## 未引的片段缺了，能用剩余片段重放吗

第一个示例中，回复只引了 A 和 B。对照时保留任务名、要求、A 和 B 的内容及顺序，只去掉 C 或换掉 C 的文字。即使 A、B 还在第 1、2 位，所有证据键的任务前缀也都变了。原回复摘要仍然匹配，带原键的回复却无法在这两个快照上重放。第二个对照故意沿用旧标识模拟副本不一致。

仅能核对 A、B 时，可以在允许的范围内查验手头引文，原始输入集合仍待核。不要把旧键按序号改成新键后称为原回复。完整快照重新可用时仍应核对原提示、原回复和调用记录。重放能还原当时的候选，当前能否展示或再次使用由调用方独立决定。

<a id="gap-only"></a>

## 回复只有缺口，如何认定属于哪个任务

例中两个任务分别给了 A、B、C 和 A、B。相同的“无法确认年份”可在两边按同一回复摘要重放。回复没有主张和证据键，不能用键推回原选段。`replay` 依据传入的任务构造候选，候选携带的任务摘要仍须和独立保存的原请求核对。即使某份回复带有证据键，相同任务快照的多次调用也须用原调用记录区分。

1. 调用方先从同一次调用记录核对任务身份、快照摘要、实际提示与回复摘要。原始提示的字节和顺序分别保留。`matches_prompt` 可以核对兼容格式，不能证明实际发出了哪一份。
2. 只有缺口而且文字有效时，展示缺口，正文和片段均为空。没有可定位的主张。`missing_text=False` 只说明通过了必要文字检查。缺口是否合理、任务是否完成仍取决于独立依据。
3. 不把输入片段自动列为引用，不合成空主张或零长区间。需要解释为何未回答时，按原任务核查获准的输入。不能证明调用配对时，保留可核实的内容和未知范围。

## 标题和缺口里的说法有出处吗

假设只给了记录 B，原文是“样地甲五月采样”。回复正文照录这句话并引 B，标题却写“样地甲五月开花”。正文的引文能够支持采样，无法证明标题中的开花。即使正文为空、缺口写明“未提供开花记录”，也要单独核查标题。缺口若写“六月没有开花”，同样要区分没有记录和没有发生。

v1 的引文区间只定位到 `Candidate.body`。核查时分别读出原回复的 `title`、`claims` 和 `gaps`。只改标题或缺口，正文与引文位置可以完全相同，回复摘要仍会改变。若有主张，包含该摘要的主张版本也随之改变。有主张时，缺口字段可以为空或只有空白和 U+FEFF，这样的字段没有解释遗漏。无主张时，缺口必须有文字。两种情况都需要有文字的标题。详见[标题与缺口回归](../tests/test_candidates.py)。

## 追加后怎样判断还是原来的片段

同一份正文可以有不同的结论边界。以 `甲\n\n乙🌱\n\n甲` 为例，`\n` 表示一个 LF。两处空行都可以出现在结论内部，也可以由组装时插入。按 UTF-8 字节计，作为一条结论时区间是 `[0,17)`。分成三条时，区间依次是 `[0,3)`、`[5,12)`、`[14,17)`。两处“甲”还可能引用不同原件。只按空行拆分或按文字搜索都无法还原原始对应关系。[四种分段对照](../tests/test_candidates.py)用同一任务和同样的正文，分别核对原回复摘要、结论标识、字节区间与引用。

`Fragment.start/end` 只适用于 `Candidate.body`。第一段示例中，调用方用 `append_to` 在前文和候选之间插入两个 LF。追加到“前文”后，新增内容的起点是字节偏移 8（从 0 计）。前文末尾再加一个表情和 CRLF，起点变为 14。原件中的 `Evidence.start/end` 不跟着移动。标题、缺口与正文分开核对。

调用方应先核实原任务、原回复、组装配方及实际采用的前文版本，再按最终拼接方式重算坐标。逐条对照新位置的文字、原件身份、版本、摘要、原件区间及引用次序。两份候选同文换引时，只比较正文会把 B 误当成 A。使用者改写了内容或更换了引用时，原候选可供比较，不能把原候选的来源直接标到改写内容上。`Candidate.base` 只标识任务所带的基础版本，不证明后来采用了哪一版前文。

历史回复即使能重放，仍须检查 `Replay.missing_text`。第一段示例的历史回复只有标题缺字，保留旧结果供查阅，不能当作合格的新候选。示例在内存中计算摘要演示接口，正式核验应从独立记录取得预期摘要。

<a id="successive"></a>

## 后一次整理看过哪些前文依据

一份花期报告先引用 A，后来追加一段引用 C。两个片段各自都能核对到原句。要判断两次整理各自有没有看到另一种说法，需要保留每次任务的输入。只有基础版本标识时，无从读出前文内容。

```python
from dataclasses import asdict
import json
from llm_wiki_core import RECIPE, Task, assemble
from knowledge_semantics import Evidence, Ref

def piece(key, text):
    data = text.encode()
    return Evidence.extract(Ref("survey", key, "1"), data, 0, len(data))

a = piece("A", "样地甲五月开花。")
c = piece("C", "样地甲五月未开花。")

def cite(task, item):
    key, = [k for k, e in task.sources().items() if e == item]
    raw = json.dumps(dict(contract=RECIPE, title="花期", gaps="", claims=[
        dict(id="flower", text=item.quote, sources=[key])
    ]), ensure_ascii=False)
    return assemble(task, raw)

initial = Task("first", "核对同期花期。", (a, c))
base = Ref("report", "spring", "1")
first = cite(initial, a)
alone = Task("update", initial.goal, (c,), base=base)
both = Task("update", initial.goal, (a, c), base=base)
left, right = cite(alone, c), cite(both, c)
assert left.base == right.base == base
for task, selected in ((initial, (a, c)), (alone, (c,)), (both, (a, c))):
    data = json.loads(task.prompt().split("\nDATA_JSON\n", 1)[1])
    assert data["context"] == "" and data["definitions"] == []
    assert tuple(data["evidence"]) == tuple(task.sources())
    assert list(data["evidence"].values()) == [asdict(e) for e in selected]
assert left.body == right.body == c.quote
assert left.fragments[0].claim.evidence == right.fragments[0].claim.evidence == (c,)
assert left.fragments[0].claim.ref != right.fragments[0].claim.ref
assert first.body == a.quote
for request, result, cited in ((initial, first, a), (alone, left, c), (both, right, c)):
    assert result.task_digest == request.fingerprint and result.base == request.base
    fragment, = result.fragments
    assert tuple(request.sources()[k] for k in fragment.sources) == (cited,)
    assert fragment.claim.evidence == (cited,)
assert set(initial.sources()).isdisjoint(both.sources())
```

上例假设观测时间、对象和范围相同。三份输入都没有额外上下文或定义。实际核查要区分“没有把 A 选作证据”和“没有看到 A 的说法”。即使只选 C，若上下文里已经写了 A 的内容，仍可能影响生成，但不能凭上下文给 A 补上证据键。

`alone` 和 `both` 是两种备选输入，为对照只改变选段。实际发起两次调用应分别登记。首轮给了 C 却没引。后一次只给 C 和同时给 A、C，能生成同样的新增文字和引文。只有后一种输入包含 A 的说法。两种情况下，合成后的报告都要核对前后分歧。不能把后一次引了 C 算作首轮已处理 C，也不能从基础版本标识推断调用方还发送了哪些内容。实际使用须另核发出的请求。

<a id="placements"></a>

## 重放同一份候选，会多出一段吗

`replay` 根据任务和回复还原候选。最终文本由调用方决定。下面用同一候选做两次拼接，前文里故意放了相同的句子。每次实际拼接都多出一个位置。重新读取候选或打开预览都不能证明已经采用。

```python
from hashlib import sha256
import json
from knowledge_semantics import Evidence, Ref
from llm_wiki_core import RECIPE, Task, assemble, replay

line = "五月开花。".encode()
source = Evidence.extract(Ref("note", "A", "1"), line, 0, len(line))
v1, v2, v3 = (Ref("report", "monthly", n) for n in ("1", "2", "3"))
task = Task("spring", "记录花期。", (source,), base=v1)
key, = task.sources()
raw = json.dumps(dict(contract=RECIPE, title="花期", gaps="",
                      claims=[dict(id="month", text=source.quote, sources=[key])]))
original = assemble(task, raw)
# 演示用。实际核对时从独立保存的原记录取摘要。
recorded = replay(task, raw, expected_digest=sha256(raw.encode()).hexdigest())
assert not recorded.missing_text and recorded.candidate == original
part, = original.fragments
assert (part.start, part.end) == (0, 15)

def append(prefix, candidate):
    before = prefix + b"\n\n"
    fragment, = candidate.fragments
    return before + candidate.body.encode(), (len(before) + fragment.start, len(before) + fragment.end)

second, one = append(line, original)
third, two = append(second, recorded.candidate)
assert second == line + b"\n\n" + line
assert third == line + b"\n\n" + line + b"\n\n" + line
assert (one, two) == ((17, 32), (34, 49))
assert third.find(line) == 0 and third.count(line) == 3
assert third[slice(*one)] == third[slice(*two)] == line
# 调用方按目标版本记录本次新增的位置、实际前版和有序引文。
versions = {v1: line, v2: second, v3: third}
placements = {v2: (v1, one, part.sources), v3: (v2, two, recorded.candidate.fragments[0].sources)}
for target, (previous, span, sources) in placements.items():
    start, end = span
    assert versions[target][:start] == versions[previous] + b"\n\n"
    assert versions[target][start:end] == line
    assert tuple(task.sources()[k] for k in sources) == (source,)
assert original.base == recorded.candidate.base == v1
assert part.sources == (key,) and part.claim.evidence == (source,)
assert (source.start, source.end) == (0, 15)
```

第三版的实际前文是第二版，候选仍绑定第一版。例中第三版完整保留第二版的字节，所以第一次追加的位置仍能在第三版核对。前文经过编辑时须重新核对。

同一个候选片段可对应多个最终位置。若只按任务、回复和主张标识保存最后一个位置，会丢掉第一次拼接。若按同文查找，又会误认最初的前文。调用方应分别保留目标版本、实际前文版本、每次拼接的范围和有序引文。比较过候选但没有加入正文时，不给原有句子补上这份候选的出处。

## 同一句观测，为什么能得到两个不同结论

[两版标准的对照](../tests/test_candidates.py)中，观测记录写明五月的露地样方内只有一朵花开放。第一版要求五月至少一朵开放，第二版要求五月露地至少两朵开放。“符合第一版”和“未达到第二版”可以同时成立。若原文只说“看到一朵”，就不能断定总数不足两朵。

`Task.definitions` 保留定义的版本、含义与适用条件。v1 给每条 `claim` 附上本次任务的全部定义，`claim.links()` 为它们生成 `depends` 关系。两条结论都会关联两版标准，单看依赖关系无法知道每句话实际采用了哪一版。核查时要逐句读出所用标准，再查 `claim.evidence` 中的实际引文能否满足条件。只有缺口时没有主张可查，仍须回到原任务核对定义。

## 现有结果怎样解释

1. 用准确的任务、实际提示词、原始回复及其独立保存的摘要核对原结果。`Task.matches_prompt` 兼容已记录的历史顺序，`replay` 按原摘要还原候选。旧记录缺少必要文字时，保留原值和 `missing_text` 标记，仅供查阅。不能按当前规则重写历史输入。
2. `Task.sources()` 给出本次任务的证据键与片段。调用方要独立确认实际发送了哪些材料。仅凭候选中的 `Fragment.sources` 无法恢复所有选入但未引的输入，也无法证明实际发送范围。
3. 用任务指纹、回复摘要和原结论标签识别主张。对照 `Candidate.body` 的原始 UTF-8 字节与片段左右边界。相同文字可能在多个位置出现。修改正文、追加基稿或改变分隔符后，调用方须重新核对最终位置。
4. 每个片段可有多条引用。按原顺序逐条保留证据键和具体位置。示例中的集合差只用于发现未引输入，不用于计数独立来源或丢弃重复引用位置。
5. 追加后的新材料只能作为本次补查，除非能证明它已在原请求中。缺少原输入时仍可检查手头的引用，原选段覆盖标为未知。

## 可选比较步骤的设计边界

将来若要增加可复用的比较能力，应作为独立步骤接收准确候选、对应的有序证据集合和调用方提供的要求清单。无需调用方的数据库、身份系统或工作流。先验证现有数据结构是否足够，新增通用类型通过公开依赖引入。

| 维度 | 输出需要保留什么 | 反例 |
| --- | --- | --- |
| 所引依据 | 按出现位置拆开可核实的事实，每条引文的适用范围、关系和理由 | A 有依据不能替引用 B 的句子消除错引 |
| 范围内分歧 | 分别保留支持、反对、部分支持、条件待核及无法判断的证据组 | A 和 C 调换输入顺序后，仍须能指出双方；不同年份不能直接报冲突 |
| 联合支持 | 明示所需的多份依据、连接前提和计算规则 | 缺少一项必要前提时不得标记整句有据 |
| 任务覆盖 | 按独立要求列出已答、漏答和明确保留未知的内容 | 每个已写句子都带引用，仍可能漏答另一对象 |
| 检查进度 | 记录应查、已查、未查及失败项，保留判断方法与版本 | 少项、额外标识、重复标识或中断不得静默填补为中性 |

现有 v1 提示要求所引依据支持整条主张。多个键能组装通过，只说明满足结构约束。例如一份观测缺年份，另一份表只登记批次，不能因为两个键都有效就断定观测属于该年。若另有可靠的记录对应关系，可在独立比较中写明联合依据和连接条件。不要把组合判断记成每条引文都充分支持，也不要用后加的依据改变对原回复的评价。

候选中的 `gaps` 是生成方给出的说明，空字符串不证明没有遗漏。报告冲突可以满足任务要求，事实本身仍可能无法确定。收到不完整结果时保留首答和错误原因，不自行补发、改写或挑选较优答复。调用方负责外部权限、调用策略、最终采纳与持久化。

[组装与重放实现](../src/llm_wiki_core/__init__.py) · [候选测试](../tests/test_candidates.py)
