# 从候选稿反查原始证据

2026-12-18 · 设计说明，供评审。当前[片段协议](FRAGMENTS_V1.md)负责组织输入、组装候选和重放。本文的逐项语义判断与要求覆盖检查属于候选设计，不向 `wiki-fragments-v1` 增加字段，不自动调用模型。

## 哪些材料给过，哪些真正被引用

一份花期报告用到三条记录。A 说样地甲五月开花，B 只说五月采样，C 说同年同一对象五月未开花。同样的句子可能引错记录，也可能正确引用一份材料但遗漏相反的那份。

以下例子只需本库及其已声明依赖。可按[安装与示例](../README.md#quickstart)设置路径。所有示例在内存中运行，不产生模型请求。

```python
import json
from llm_wiki_core import RECIPE, Task, assemble, replay
from knowledge_semantics import Evidence, Ref

def piece(name, line):
    data = line.encode()
    return Evidence.extract(Ref("record", name, "1"), data, 0, len(data))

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
assert left.end <= right.start
assert left.sources == (ka,) and right.sources == (kb,)
body = draft.body.encode()
for part in draft.fragments:
    assert body[part.start:part.end] == a.quote.encode()
assert set(task.sources()) - set(left.sources) == {kb, kc}
assert set(task.sources()) - set(left.sources + right.sources) == {kc}

# 此处模拟保留首答摘要。实际使用时由调用方取回原记录。
digest = draft.response_digest
assert replay(task, raw, expected_digest=digest).candidate == draft
try:
    replay(task, raw + " ", expected_digest=digest)
except ValueError as error:
    assert str(error) == "recorded reply digest mismatch"
else:
    raise AssertionError("replayed changed reply")
```

前三次尝试中，两次成功组装只确认输入结构和证据键有效。B 没有证明五月开花。C 没有被第一份稿件引用，但仍在原任务内。第三次使用另一任务的键，即使两份任务中 A 的字节完全相同，也不能跨任务引用。

最后一个候选的第一处文字引 A，第二处引 B。查第一处要能找到“只在别处引用的 B”和“全稿未引的 C”。用整稿已引集合筛选会丢掉 B，用正文第一次匹配会把第二处也指向 A。最后给原回复增加一个空格，语义和解析结果未变，原始字节已变，按旧摘要重放必须失败。

## 现有结果怎样解释

1. 用准确的任务、实际提示词、原始回复及其独立保存的摘要核对原结果。`Task.matches_prompt` 兼容已记录的历史顺序，`replay` 按原摘要还原候选。旧记录缺少必要文字时保留缺口。不能按当前规则重写历史输入。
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

候选中的 `gaps` 是生成方给出的说明，空字符串不证明没有遗漏。报告冲突可以满足任务要求，事实本身仍可能无法确定。收到不完整结果时保留首答和错误原因，不自行补发、改写或挑选较优答复。调用方负责外部权限、调用策略、最终采纳与持久化。

[组装与重放实现](../src/llm_wiki_core/__init__.py) · [候选测试](../tests/test_candidates.py)
