from langchain_core.runnables import RunnableConfig
from typing import TypedDict
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from psycopg.types.json import Jsonb

from language import answer, extract, guard, live, retrieve
from storage import connect, mirror, tomorrow

MENU = "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule."
ASK = "What is the appliance problem, nearby landmark and preferred start (09:00, 11:00, 14:00 or 16:00 IST)?"
HOURS = (9, 11, 14, 16)


class State(TypedDict, total=False):
    visit: int
    reply: str
    path: list[str]
    route: str
    status: str
    reason: str
    message: str
    details: dict
    sources: list[dict]
    offer: dict
    mode: str
    prompt: str


def step(s, node, route="save", **kw):
    return dict(path=s["path"] + [node], route=route, **kw)


def calling(s, runtime: Runtime):
    v = runtime.context["v"]
    t = s["reply"].strip().lower()

    def move(*args, **kwargs):
        return step(s, "calling", *args, **kwargs)

    if v["dnc"]:
        return move("suppressed", message="", reason="Do not call")
    if guard(t) == "opt_out":
        return move("decision", status="opt_out")
    if guard(t) == "urgent":
        return move("detail")
    if v["status"] in ("cancelled", "human", "waiting"):
        return move("suppressed", message="", reason="No active automated call")
    if v["status"] in ("clarify", "alternative", "collecting") and t in (
        "9",
        "11",
        "14",
        "16",
    ):
        return move("detail")
    if t in ("", "no answer") or (t.isdigit() and t not in ("1", "2", "3")):
        v["attempts"] += 1
        why = "No answer" if t in ("", "no answer") else "Invalid key"
        return move(
            "handoff" if v["attempts"] >= 2 else "save",
            reason=why,
            message="Retry once. " + MENU
            if why == "Invalid key"
            else "Hold for one retry.",
        )
    if t == "2" or guard(t) == "cancel":
        return move("decision", status="cancelled")
    if v["status"] == "offered":
        if t in ("1", "accept", "yes", "हाँ"):
            return move("decision", status="accepted")
        return move("handoff", reason="Offer not accepted")
    if t in ("1", "3"):
        action = "confirm" if t == "1" else "reschedule"
        return move(
            "detail",
            status="collecting",
            reason=action,
            message=(
                "Confirmation received. " if t == "1" else "Let’s find another time. "
            )
            + ASK,
        )
    return move("detail")


def extract_empty(v):
    return dict(
        customer_id=v["customer"],
        visit_id=v["id"],
        appliance_issue=None,
        landmark=None,
        requested_slot=None,
        intent="unknown",
        urgency="normal",
        ambiguity=False,
        handoff_reason=None,
    )


def detail(s, runtime: Runtime, config: RunnableConfig):
    v = runtime.context["v"]
    if s["reply"].strip() in ("1", "3"):
        return step(s, "detail", details=dict(extract_empty(v), intent=s["reason"]))
    try:
        d = extract(v, s["reply"], config)
    except Exception as exc:
        return step(
            s, "detail", "handoff", reason="Extraction failed: " + type(exc).__name__
        )
    data = d.model_dump()
    for k in ("appliance_issue", "landmark", "requested_slot"):
        if data[k] is None and not (k == "requested_slot" and d.ambiguity):
            data[k] = s["details"].get(k)

    def move(route, **kw):
        return step(s, "detail", route, details=data, **kw)

    if d.urgency == "urgent":
        return move(
            "handoff",
            reason="Urgent safety concern",
            message="Please stop using the appliance and stay clear. Urgent human review requested.",
        )
    if d.intent in ("cancel", "opt_out"):
        return move(
            "decision", status="cancelled" if d.intent == "cancel" else "opt_out"
        )
    if d.intent == "unavailable" or d.handoff_reason:
        return move(
            "handoff",
            reason=d.handoff_reason or "Customer unavailable; dispatch blocked",
        )
    if d.intent == "question":
        return move("rag")
    if (
        d.intent == "unknown"
        or d.ambiguity
        or not all(data[k] for k in ("appliance_issue", "landmark", "requested_slot"))
    ):
        if s["status"] == "clarify":
            return move("handoff", reason="Details still unclear")
        return move(
            "save", status="clarify", reason="Missing or uncertain details", message=ASK
        )
    if (
        s["status"] not in ("collecting", "clarify", "confirmed", "alternative")
        or not v["consent"]
    ):
        return move("save", reason="Need explicit choice", message=MENU)
    return move("decision", status="ready")


def rag(s, config: RunnableConfig):
    docs = retrieve(s["reply"])
    try:
        response = answer(s["reply"], docs, config) if len(docs) == 1 else None
    except Exception:
        response = None
    if not response:
        return step(
            s,
            "rag",
            "handoff",
            sources=docs,
            reason="Insufficient evidence",
            message="I cannot verify that from our guide. A person will follow up.",
        )
    return step(
        s, "rag", sources=docs, reason="Verified " + docs[0]["id"], message=response
    )


def free(db, h, visit):
    return db.execute(
        """SELECT id FROM technicians WHERE NOT EXISTS
      (SELECT FROM schedule WHERE day=%s AND slot=%s AND tech=id AND visit<>%s)
      ORDER BY id LIMIT 1""",
        (tomorrow(), h, visit),
    ).fetchone()


def offer(db, old):
    if not old:
        return {}
    w = db.execute(
        """SELECT w.visit FROM waiting w JOIN visits v ON v.id=w.visit
        JOIN customers c ON c.id=v.customer WHERE preferred=%s AND status='waiting'
        AND NOT dnc ORDER BY w.visit LIMIT 1""",
        (old["slot"],),
    ).fetchone()
    if w:
        db.execute(
            "UPDATE visits SET status='offered',reason='Matching opening; pending acceptance' WHERE id=%s",
            (w["visit"],),
        )
        db.execute(
            "UPDATE waiting SET offered_by=%s WHERE visit=%s", (old["tech"], w["visit"])
        )
        return dict(w, slot=old["slot"], tech=old["tech"])
    return {}


def decision(s, runtime: Runtime):
    db = runtime.context["db"]
    i = s["visit"]
    status = s["status"]
    old = db.execute(
        "SELECT * FROM schedule WHERE visit=%s AND day=%s", (i, tomorrow())
    ).fetchone()

    def move(**kw):
        return step(s, "decision", **kw)

    if status == "opt_out":
        db.execute(
            "UPDATE customers SET dnc=true WHERE id=%s",
            (runtime.context["v"]["customer"],),
        )
        return move(
            details=dict(s["details"], intent="opt_out"),
            reason="Contact suppressed; hold for manual review",
            message="No more calls.",
        )
    if status == "cancelled":
        db.execute("DELETE FROM schedule WHERE visit=%s", (i,))
        return move(
            details=dict(s["details"], intent="cancel"),
            reason="Customer cancelled",
            message="Visit cancelled.",
            offer=offer(db, old),
        )
    if status == "accepted":
        h = db.execute("SELECT preferred FROM waiting WHERE visit=%s", (i,)).fetchone()[
            "preferred"
        ]
    else:
        h = s["details"]["requested_slot"]
    tech = free(db, h, i)
    if not tech:
        options = [x for x in HOURS if free(db, x, i)]
        if (
            not options
            or status == "accepted"
            or runtime.context["v"]["status"] == "alternative"
        ):
            return step(s, "decision", "handoff", reason="No agreed opening")
        return move(
            status="alternative",
            reason="Requested slot full",
            message="Full. Choose a start hour (IST): " + str(options),
        )
    db.execute(
        """INSERT INTO schedule VALUES(%s,%s,%s,%s)
        ON CONFLICT(visit) DO UPDATE SET tech=excluded.tech,slot=excluded.slot,day=excluded.day""",
        (tomorrow(), tech["id"], h, i),
    )
    db.execute("DELETE FROM waiting WHERE visit=%s", (i,))
    return move(
        status="confirmed",
        details=dict(
            s["details"],
            requested_slot=h,
            intent="confirm" if status == "accepted" else s["details"]["intent"],
        ),
        reason=f"Accepted {h}:00; technician {tech['id']} available",
        message=f"Booked for {h}:00 IST.",
        offer=offer(db, old) if old and old["slot"] != h else {},
    )


def handoff(s):
    return step(
        s,
        "handoff",
        status="human",
        details=dict(s["details"], handoff_reason=s["reason"]),
        message=s.get("message")
        if s["reason"] in ("Urgent safety concern", "Insufficient evidence")
        else "Automation paused for human review.",
    )


def save(s, runtime: Runtime):
    db, v = runtime.context["db"], runtime.context["v"]
    db.execute(
        """UPDATE visits SET status=%s,details=%s,reason=%s,attempts=%s,consent=%s WHERE id=%s""",
        (
            s["status"],
            Jsonb(s["details"]),
            s["reason"],
            v["attempts"],
            v["consent"] or s["reply"].strip() in ("1", "3"),
            s["visit"],
        ),
    )
    return step(s, "save", "end")


builder = StateGraph(State, context_schema=dict)
for fn in (calling, detail, rag, decision, handoff, save):
    builder.add_node(fn)
builder.add_edge(START, "calling")
for node, targets in {
    "calling": ["detail", "decision", "handoff", "save", "suppressed"],
    "detail": ["handoff", "rag", "decision", "save"],
    "rag": ["handoff", "save"],
    "decision": ["handoff", "save"],
}.items():
    builder.add_conditional_edges(
        node,
        lambda s: s["route"],
        {t: END if t == "suppressed" else t for t in targets},
    )
builder.add_edge("handoff", "save")
builder.add_edge("save", END)
graph = builder.compile()


def turn(i, reply, event=None, *, callbacks=None):
    event = event or uuid4()
    with connect() as db:
        # One dispatcher for this small depot. Serialize capacity checks and event replay.
        db.execute("SELECT pg_advisory_xact_lock(73129)")
        row = db.execute("SELECT * FROM responses WHERE event=%s", (event,)).fetchone()
        if row and (row["visit"], row["reply"]) != (i, reply):
            raise ValueError("Conflicting event ID")
        if not row:
            v = db.execute(
                "SELECT v.*,c.dnc FROM visits v JOIN customers c ON c.id=v.customer WHERE v.id=%s FOR UPDATE",
                (i,),
            ).fetchone()
            if not v:
                raise ValueError("Unknown visit")
            prompt = {
                "offered": "Accept offered visit?",
                "collecting": ASK,
                "clarify": ASK,
                "alternative": "Which available start?",
            }.get(v["status"], MENU)
            state = State(
                visit=i,
                reply=reply,
                path=[],
                status=v["status"],
                details=v["details"] or extract_empty(v),
                mode="live" if live() else "offline",
                prompt="" if v["dnc"] else prompt,
            )
            result = graph.invoke(
                state,
                context={"db": db, "v": v},
                config={"run_name": f"Mock visit {i}", "callbacks": callbacks},
            )
            row = db.execute(
                "INSERT INTO responses(event,visit,reply,result) VALUES(%s,%s,%s,%s) RETURNING *",
                (event, i, reply, Jsonb(result)),
            ).fetchone()
    return mirror(row)
