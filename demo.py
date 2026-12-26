import truststore

truststore.inject_into_ssl()
import json
import sys

from rich.console import Console
from rich.markdown import Markdown
from rich.table import Table

from agent import MENU, graph, turn
from cases import CASES
from language import live
from storage import ROOT, connect, logs, reconcile, seed, tomorrow

console = Console()


def board():
    with connect() as db:
        rows = db.execute((ROOT / "schedule.sql").read_text()).fetchall()
        waiting = db.execute("""SELECT visit,preferred,status FROM waiting
            JOIN visits ON visits.id=visit ORDER BY visit""").fetchall()
    table = Table(title=f"Tomorrow  /  {tomorrow()}  /  Dispatch confirmed rows only")
    for key in ("technician", "slot", "id", "name", "appliance", "status", "reason"):
        table.add_column(key, style="cyan" if key == "status" else None)
    for r in rows:
        table.add_row(*map(str, r.values()))
    console.print(table)
    console.print("Waitlist", waiting)
    console.print(
        "Human queue",
        list(
            logs.find(
                {"route": "end", "status": "human"}, {"_id": 0, "visit": 1, "reason": 1}
            )
        ),
    )


def show(doc):
    console.rule(f"Visit {doc['visit']}    /    {doc['mode']}")
    console.print(" → ".join(doc["path"]), style="bold cyan")
    console.print_json(json.dumps(doc, ensure_ascii=False))


def run_case(n):
    i, msgs, *_ = CASES[n - 1]
    for msg in msgs:
        show(turn(i, msg))


def main(args):
    console.print(
        "[bold cyan]NEIGHBOUR REPAIR[/]  /  synthetic calls  /  "
        + ("LIVE MODEL" if live() else "OFFLINE")
    )
    match args:
        case ["seed"]:
            seed()
            board()
        case ["demo"]:
            seed()
            for n in range(1, 13):
                run_case(n)
            board()
        case ["case", n] if 1 <= int(n) <= 12:
            seed()
            if n == "11":
                turn(1, "2")
            run_case(int(n))
        case ["board"]:
            board()
        case ["history", i]:
            for doc in logs.find({"visit": int(i)}).sort("at"):
                show(doc)
        case ["results"]:
            console.print(Markdown((ROOT / "RESULTS.md").read_text()))
        case ["sync"]:
            reconcile()
        case ["trace"] | ["trace-local"]:
            import os
            import time

            from langchain_core.tracers.run_collector import RunCollectorCallbackHandler
            from langchain_core.tracers.langchain import wait_for_all_tracers
            from langsmith import Client, tracing_context

            hosted = args == ["trace"]
            if hosted and (
                os.getenv("LANGSMITH_TRACING") != "true"
                or not os.getenv("LANGSMITH_API_KEY")
            ):
                raise SystemExit("Configure LangSmith first")
            if not hosted and os.getenv("LANGSMITH_TRACING", "").lower() == "true":
                raise SystemExit("Disable tracing for local verification")
            seed()
            with tracing_context(enabled=False):
                turn(9, "1")
            runs = RunCollectorCallbackHandler()
            with tracing_context(enabled=hosted):
                doc = turn(9, CASES[8][1][1], callbacks=[runs])
                assert (
                    doc["status"] == "confirmed"
                    and doc["details"]["requested_slot"] == 14
                )
                assert logs.find_one({"_id": doc["_id"]}) == doc
                with connect() as db:
                    assert (
                        db.execute(
                            "SELECT slot FROM schedule WHERE visit=9"
                        ).fetchone()["slot"]
                        == 14
                    )
                try:
                    graph.invoke(
                        {"reply": "1", "visit": 9, "path": []},
                        context={"fault": True},
                        config={
                            "run_name": "Fault injection - missing visit context",
                            "callbacks": [runs],
                        },
                    )
                except KeyError:
                    pass
            wait_for_all_tracers()
            roots = [
                r
                for r in runs.traced_runs
                if r.name in ("Mock visit 9", "Fault injection - missing visit context")
            ]
            assert [bool(r.error) for r in roots] == [False, True]

            def has_model(r):
                return (r.run_type == "llm" and not r.error) or any(
                    has_model(c) for c in r.child_runs or []
                )

            if live():
                assert has_model(roots[0])
                print("Model nested under graph:", has_model(roots[0]))
            print("Verified locally", doc["details"], "and missing-context failure")
            if not hosted:
                return
            client = Client()
            for run in roots:
                print("Checking", run.id, flush=True)
                for attempt in range(8):
                    try:
                        remote = client.read_run(run.id, load_child_runs=True)
                        if remote.end_time and (
                            run.error or not live() or has_model(remote)
                        ):
                            break
                    except Exception:
                        if attempt == 7:
                            raise
                    time.sleep(2)
                else:
                    raise RuntimeError("Trace incomplete")
                if run.error:
                    assert remote.error and "KeyError" in remote.error
                else:
                    assert not remote.error and remote.outputs["status"] == "confirmed"
                print(remote.id, "ERROR" if remote.error else "OK", remote.url)
        case ["call", i, *reply]:
            if reply:
                show(turn(int(i), " ".join(reply)))
                return
            with connect() as db:
                row = db.execute(
                    """SELECT status,dnc,preferred FROM visits v JOIN customers c
                    ON c.id=v.customer LEFT JOIN waiting w ON w.visit=v.id WHERE v.id=%s""",
                    (int(i),),
                ).fetchone()
            if (
                not row
                or row["dnc"]
                or row["status"] in ("human", "waiting", "cancelled")
            ):
                print("No eligible call")
                return
            print(
                f"Accept {row['preferred']}:00? 1 yes / 2 decline"
                if row["status"] == "offered"
                else MENU
            )
            while True:
                reply = input("Customer (q exits)> ")
                if reply == "q":
                    break
                doc = turn(int(i), reply)
                show(doc)
                if doc["status"] in ("human", "cancelled", "opt_out") or not reply:
                    break
        case _:
            print(
                "seed | demo | case 1..12 | call ID [reply] | history ID | board | sync | results | trace-local | trace"
            )


if __name__ == "__main__":
    main(sys.argv[1:])
