import os

os.environ.update(REPAIR_TEST="1", MODE="offline", LANGSMITH_TRACING="false")
import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from agent import turn
from cases import CASES, NORMAL
from language import Details
from storage import ROOT, connect, logs, reconcile, seed


@pytest.fixture(autouse=True)
def reset():
    seed()


def rows(q):
    with connect() as db:
        return db.execute(q).fetchall()


def check(i, msg):
    doc = turn(i, msg)
    assert logs.find_one({"_id": doc["_id"]}) == doc
    assert rows(f"SELECT status FROM visits WHERE id={i}")[0]["status"] == doc["status"]
    assert doc["path"][0] == "calling"
    return doc


@pytest.mark.parametrize("n", range(12), ids=[f"case_{i}" for i in range(1, 13)])
def test_flow(n):
    i, inputs, status, reason = CASES[n]
    if n == 10:
        assert check(1, "2")["offer"]["visit"] == 11
        assert not rows("SELECT FROM schedule WHERE visit=11")
    out = [check(i, r) for r in inputs]
    d = out[-1]
    assert d["status"] == status and d["reason"].startswith(reason)
    assert len(rows(f"SELECT * FROM responses WHERE visit={i}")) == len(inputs)
    if status == "human":
        assert "handoff" in d["path"]
    if n in (0, 1):
        assert check(i, inputs[0])["status"] == "human"
    if n == 2:
        assert out[0]["status"] == "collecting"
    if n == 3:
        assert d["details"]["requested_slot"] is None and "?" in d["message"]
    if n == 4:
        assert "[11, 16]" in d["message"]
    if n == 5:
        assert "stop using" in d["message"]
    if n == 6:
        assert not d["sources"] and not any(c.isdigit() for c in d["message"])
    if n == 7:
        assert check(i, "1")["route"] == "suppressed"
        assert rows("SELECT dnc FROM customers WHERE id=8")[0]["dnc"]
    if n == 8:
        assert d["details"]["landmark"] == "near Lotus School"
    if n == 9:
        assert not rows("SELECT FROM schedule WHERE visit=1")
    if n == 10:
        assert rows("SELECT slot FROM schedule WHERE visit=11") == [{"slot": 9}]
    if n == 11:
        assert "299" in out[1]["message"] and out[1]["sources"]


def test_race():
    # 16:00 has two free technicians. Fill one, race for the other.
    for i in [1, 2, 3]:
        check(i, "3")
    msg = NORMAL.replace("9 am", "4 pm")
    check(1, msg)
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda i: check(i, msg), [2, 3]))
    assert sorted(r["status"] for r in results) == ["alternative", "confirmed"]
    assert len(rows("SELECT DISTINCT tech FROM schedule WHERE slot=16")) == 3
    assert not rows(
        "SELECT tech,slot FROM schedule GROUP BY day,tech,slot HAVING count(*)>1"
    )


def test_seed_and_replay():
    assert [
        len(rows("SELECT * FROM " + t)) for t in ["schedule", "technicians", "waiting"]
    ] == [10, 3, 4]
    key = uuid4()
    d = turn(1, "2", key)
    assert d == turn(1, "2", key)
    assert len(rows("SELECT FROM responses")) == 1
    logs.delete_many({})
    reconcile()
    assert logs.find_one() == d


def test_hindi():
    check(1, "1")
    assert check(1, "फ्रिज खराब है, स्कूल के पास, नौ बजे")["status"] == "confirmed"


def test_examples():
    examples = (ROOT / "examples.jsonl").read_text(encoding="utf8").splitlines()
    assert len(examples) == 10
    for line in examples:
        Details.model_validate(json.loads(line)["output"])


def test_choose_alternative():
    check(5, "3")
    assert check(5, NORMAL)["status"] == "alternative"
    assert check(5, "16")["status"] == "confirmed"
    assert rows("SELECT slot FROM schedule WHERE visit=5") == [{"slot": 16}]


def test_all_cases_together():
    for i, msgs, status, _ in CASES:
        for msg in msgs:
            d = check(i, msg)
        assert d["status"] == status
    assert len(rows("SELECT FROM responses")) == logs.count_documents({})
    assert len(rows("SELECT FROM schedule")) == 10


def test_reverse_completed_booking():
    check(1, "1")
    assert check(1, NORMAL)["status"] == "confirmed"
    assert check(1, "Actually, I will not be home")["status"] == "human"
    assert not rows("SELECT FROM visits WHERE id=1 AND status='confirmed'")


def test_database_rejects_duplicate():
    from psycopg.errors import UniqueViolation

    with pytest.raises(UniqueViolation):
        with connect() as db:
            db.execute(
                "INSERT INTO schedule SELECT day,tech,slot,11 FROM schedule WHERE visit=1"
            )
    assert not rows("SELECT FROM schedule WHERE visit=11")


def test_trace_pair_locally():
    from langchain_core.tracers.context import collect_runs
    from agent import graph

    check(9, "1")
    with collect_runs() as runs:
        assert check(9, CASES[8][1][1])["status"] == "confirmed"
        with pytest.raises(KeyError):
            graph.invoke({"reply": "1", "visit": 9, "path": []}, context={"fault": True})
    assert [bool(run.error) for run in runs.traced_runs] == [False, True]
