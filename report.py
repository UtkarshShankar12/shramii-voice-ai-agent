"""Build the review packet from pytest XML and the most recent demo."""

import json
import sys
from xml.etree import ElementTree

from storage import ROOT, connect, logs

labels = [
    "Invalid key",
    "No answer",
    "Reversal",
    "Vague time",
    "Full slot",
    "Burning smell",
    "Unknown repair price",
    "Opt-out",
    "Bilingual confirmation",
    "Release and offer",
    "Explicit acceptance",
    "FAQ and reschedule",
]


def report(path):
    suite = ElementTree.parse(path).find("testsuite")
    lines = [
        "# Offline integration results",
        "",
        f"pytest • {suite.get('timestamp')} • {suite.get('time')} s",
        "",
        "| Test | Outcome |",
        "|---|---|",
    ]
    for case in suite.findall("testcase"):
        name = case.get("name")
        if "[case_" in name:
            n = int(name.split("_")[-1].rstrip("]"))
            name = f"{n}. {labels[n - 1]}"
        status = next(
            (
                k.upper()
                for k in ["error", "failure", "skipped"]
                if case.find(k) is not None
            ),
            "PASS",
        )
        lines.append(f"| {name} | {status} |")
    (ROOT / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf8")
    docs = list(logs.find().sort("at"))
    with connect() as db:
        schedule = db.execute((ROOT / "schedule.sql").read_text()).fetchall()
        assert (
            len(docs)
            == db.execute("SELECT count(*) FROM responses").fetchone()["count"]
        )
        assert len({(r["technician"], r["slot"]) for r in schedule}) == len(schedule)
        print(len(docs), "events;", len(schedule), "distinct assignments")
    sample = next(d for d in docs if d["visit"] == 6 and d["status"] == "human")
    (ROOT / "saved-document.json").write_text(
        json.dumps(sample, indent=2, ensure_ascii=False), encoding="utf8"
    )
    return docs, schedule


if __name__ == "__main__":
    report(sys.argv[1])
