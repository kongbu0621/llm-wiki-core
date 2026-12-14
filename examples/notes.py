import json
from knowledge_semantics import Evidence, Ref
from llm_wiki_core import Task, generate


def recorded_reply(prompt):
    data = json.loads(prompt.split("\nDATA_JSON\n", 1)[1])
    key = next(iter(data["evidence"]))
    return json.dumps(dict(contract="wiki-fragments-v1", title="Reading notes",
                           claims=[dict(id="a", text="Open in May.", sources=[key])],
                           gaps="June unknown."))


source = b"Open in May."
task = Task("sample", "Opening season?", (Evidence.extract(Ref("notes", "a", "1"),
                                                          source, 0, len(source)),))
candidate = generate(task, recorded_reply)
print(candidate.body, candidate.gaps)
