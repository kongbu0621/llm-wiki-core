from dataclasses import asdict, replace
import json
from knowledge_semantics import Evidence, Ref
from llm_wiki_core import Task, assemble, generate


exchanges = []


def recorded_reply(prompt):
    data = json.loads(prompt.split("\nDATA_JSON\n", 1)[1])
    key, = data["evidence"]
    raw = json.dumps(dict(contract="wiki-fragments-v1", title="Reading notes",
                          claims=[dict(id="a", text="Open in May.", sources=[key])],
                          gaps="June unknown."))
    exchanges.append((prompt, raw))
    return raw


source = b"Open in May."
task = Task("sample", "Opening season?", (Evidence.extract(Ref("notes", "a", "1"),
                                                          source, 0, len(source)),))
candidate = generate(task, recorded_reply)

# A calendar hint changes the prompt but supplies no additional source.
# Compare two in-memory snapshots, without calling a provider.
hint = "A visitor expects the site to open in June."
updated = replace(task, context=hint)
with_hint = generate(updated, recorded_reply)
updated_prompt, updated_reply = exchanges[-1]
data = json.loads(updated_prompt.split("\nDATA_JSON\n", 1)[1])
key, = updated.sources()
if data["context"] != hint or data["evidence"] != {key: asdict(task.evidence[0])}:
    raise AssertionError("context and evidence must stay separate")
if updated.fingerprint == task.fingerprint:
    raise AssertionError("context must be part of the task snapshot")
if (with_hint.body != candidate.body or with_hint.gaps != "June unknown."
        or with_hint.fragments[0].claim.evidence != task.evidence):
    raise AssertionError("the recorded reply left June unresolved")

# Neither the hint nor a citation key from the old prompt can be cited here.
rejected = []
for key in ("context", candidate.fragments[0].sources[0]):
    # Change only the cited key in a fresh copy of the same reply.
    reply = json.loads(updated_reply)
    reply["claims"][0]["sources"] = [key]
    try:
        assemble(updated, json.dumps(reply))
    except ValueError as error:
        if str(error) != "too many or unknown sources":
            raise
        rejected.extend(reply["claims"][0]["sources"])
    else:
        raise AssertionError("accepted a key outside the supplied evidence")

print(candidate.body, candidate.gaps)
