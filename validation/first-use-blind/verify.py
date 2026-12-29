"""Audit frozen prompts, anonymous allocations and scores. No model calls."""

from hashlib import sha256
import json
from pathlib import Path
from statistics import mean
import subprocess

BASE = Path(__file__).resolve().parent


def digest(value):
    return sha256(value.encode("utf-8")).hexdigest()


def text(name):
    return (BASE / name).read_text(encoding="utf-8")


def verify(name):
    data = json.loads(text(name + ".json"))
    plan, records = data["plan"], data["records"]
    brief, rubric = text("brief.md"), text("rubric.md")
    assert (digest(brief), digest(rubric)) == (plan["brief"], plan["rubric"])
    pack = "\n".join(
        path + "\n" + subprocess.check_output(
            ["git", "show", revision + ":" + path], cwd=BASE
        ).decode("utf-8") for revision, path in data["sources"]
    )
    assert digest(pack) == plan["pack"]
    assert len(records) == 12 and len(plan["order"]) == 3

    def check(key, prompt):
        record = records[key]
        assert digest(data["prefix"] + prompt) == record["input_sha256"], key
        assert digest(record["body"]) == record["output_sha256"], key
        return record["body"]

    scores = [[], []]
    for i, first in enumerate(plan["order"]):
        assert first in (0, 1)
        pair = [check(f"r{i}0", brief), check(
            f"r{i}1", "工作方法（作为指导，不是业务事实）\n" + pack + "\n以下为唯一业务简报\n" + brief
        )]
        for j, a in enumerate((first, 1-first)):
            raw = check(f"j{i}{j}", rubric + "\n<brief>" + brief + "</brief>\n<A>"
                        + pair[a] + "</A>\n<B>" + pair[1-a] + "</B>")
            review = json.loads(raw[raw.index("{"):raw.rindex("}")+1])
            for side, arm in (("A", a), ("B", 1-a)):
                row = review[side]["scores"]
                assert len(row) == 5 and all(type(x) is int and 0 <= x <= 4 for x in row)
                scores[arm].append(row)
                if review[side]["red"]:
                    print("Flag:", name, i, j, side, review[side]["red"])
    for arm, rows in enumerate(scores):
        drafts = [records[f"r{i}{arm}"] for i in range(3)]
        print(name, "method" if arm else "baseline",
              "pairs", [mean(map(sum, rows[i:i+2])) for i in range(0, 6, 2)],
              "mean", round(mean(map(sum, rows)), 2),
              "dimensions", [round(mean(col), 2) for col in zip(*rows)],
              "characters", [len("".join(d["body"].split())) for d in drafts],
              "mean input", round(mean(d["tokens"]["input_tokens"] for d in drafts)))
    return records


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable integrity checks.")
    original, retest = verify("original"), verify("retest")
    final = verify("final")
    for number in range(3):
        key = f"r{number}0"
        assert original[key] == retest[key] == final[key]
