# A 20-minute technical review

## Minutes 0–3 | Tell one story

Start with visit 5. The customer presses 3 and asks for 09:00. Three technicians are already occupied. The system returns 11 and 16. The customer can keep 11 or move to 16. Ask the interviewer to pick one, then show the persisted result with history 5.

Explain the distinction between **held**, **collecting** and **confirmed**. The first reserves capacity, the second records an intention and the third permits dispatch. A customer who changes their mind moves to human review. The calendar row remains reserved while someone checks the change.

## Minutes 3–7 | Follow the code

1. demo.py displays the Rich dashboard. cases.py contains reproducible replies. Neither decides availability.
2. agent.turn loads a locked visit. A TypedDict passes visit, reply, prompt, status, details, path, route, reason and optional sources or offer. The runtime context keeps the SQL connection out of conversational state.
3. Each node returns a partial update. step appends the node name. The route field selects a conditional edge. Reading path explains the route a specific event took. The response table preserves earlier turns after status changes.
4. Calling handles invalid keys, no answer and suppression. Two failed attempts across the visit trigger review. A later blocked attempt produces no outgoing message. A 1 or 3 opens collection. A 2 releases capacity.
5. Detail asks for missing fields. A second unresolved reply goes to handoff. Hazard phrases bypass model calls. Handoff stores a reason and blocks automatic scheduling. Staff can inspect the queue. Resolution would be a separate authenticated event in production.

## Minutes 7–11 | Separate extraction from decisions

language.py defines Details. Pydantic restricts intent, urgency and hours. The graph supplies trusted IDs. Null means the user has not supplied a value. The agent never chooses an arbitrary hour for “after lunch”. Converting 2 pm to 14 is normalization. The schema cannot prove a model understood the sentence correctly.

In live mode ChatPromptTemplate feeds ChatOpenAI with structured output. Offline mode uses lexical rules. Both produce the same schema. Mention which mode is on screen. The ten JSONL pairs are supervised examples, with the reply and IDs as input.

The RAG node searches faq.json using phrases. A small catalog makes retrieval inspectable. The live model sees the retrieved sentence and question. Only an exact supported response is allowed. The offline path copies the sentence. Unknown or conflicting evidence routes to a person. Ask for the inspection fee, then compare this with a total repair quote. A larger catalog would benefit from multilingual retrieval, evaluation queries and versioned prices.

## Minutes 11–15 | Prove consistency

storage.py manages the SQL connection, seed and MongoDB projection. Tomorrow uses Asia/Kolkata. The first three reservations occupy 09:00. PostgreSQL groups changes into a transaction. The advisory lock serializes workers, the primary key protects a technician’s hour and UNIQUE(visit) prevents a second assignment. Availability excludes the caller’s own row so an unchanged appointment can succeed.

A cancellation deletes the allocation and offers it to the first matching waiting ID. Offers do not reserve capacity. Acceptance checks again. The race test fills one remaining 16:00 opening and sends two requests for the last one. Only one becomes confirmed. The duplicate-insert test bypasses application code to prove the database constraint independently.

MongoDB keeps event-shaped records. Its _id matches the SQL event UUID. A post-commit failure can leave MongoDB behind. sync reads the committed SQL responses and upserts documents. The two databases do not commit atomically.

## Minutes 15–20 | Questions to rehearse

**Why use a graph?** It makes alternate outcomes inspectable. A safety report reaches a dedicated node before any calendar write. The model has no direct SQL tools.

**Why no vector database?** Four short entries fit a transparent lexical lookup. The tradeoff is lower recall for unfamiliar wording. I prefer asking for review over inventing a repair price.

**How do you handle duplicate webhooks?** Pass the original UUID to turn. Equal replays return the stored decision. Reusing the UUID with a different input raises an error. Separate manual CLI calls generate fresh IDs.

**What does a passing test prove?** test_system.py invokes the compiled graph, reads persisted SQL status and checks the MongoDB document. report.py converts the pytest XML into a table. The tests exercise offline behavior. They do not measure multilingual model accuracy.

**How do you know tracing works?** The local collector sees a successful run and an exception from missing context. Authenticated read-back on AWS US verified the successful nested model call and the failed graph run. A burning smell produces a correct handoff, so it should not be described as a failed trace.

**What would you improve first?** Move inference outside the long lock, recheck the visit version on commit, and replace the depot lock with ordered slot locks. Add offer expiry, a durable delivery worker and consent-aware staff resolution. Evaluate noisy Hindi and mixed-language replies before connecting any phone system.
