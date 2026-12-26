# Neighbour Repair | Voice AI Agent

An outbound text simulator for tomorrow’s appliance visits. Three technicians each have four non-overlapping start times. Ten reservations leave two openings. Four additional customers wait for matching releases. All data is synthetic. No phone connection is configured.

**Verified offline** on Windows, CPython 3.14.8, a portable PostgreSQL 19 beta build and MongoDB 8.0.12. [21 tests passed](RESULTS.md), including all eight employer cases. The combined run wrote 20 responses and 20 MongoDB documents with 10 unique assignments. Qwen ran locally on CPU. Both LangSmith traces were verified on AWS US. Docker Compose and paid hosted inference remain untested. The demo video is a silent replay of persisted results.

The submission ZIP includes the three-minute demo as `Repair-demo.mp4`. The standalone source package omits the video.

## Public LangSmith traces

Both links open without signing in. The traces contain only synthetic customer data.

- [Successful appointment confirmation](https://aws.smith.langchain.com/public/557d857e-6ddc-4583-bb33-676ae01c387e/r) shows Qwen extracting the issue, landmark and 14:00 slot from a Hinglish reply. The graph commits the booking.
- [Failed graph run](https://aws.smith.langchain.com/public/10d0761d-526c-47a8-93b7-c26f1c14f672/r) shows a deliberately omitted visit context raising KeyError in the calling node. This rerun preserves the failure and removes machine-specific paths from the traceback.

## Clean checkout

Use Python 3.14, Docker Compose v2 and a UTF-8 terminal. From this directory in PowerShell run

```powershell
py -3.14 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set PG_PASSWORD in .env to a new local password before first startup. Keep it fixed for the volume. Leave MODE=offline and LANGSMITH_TRACING=false. The ports are loopback only. MongoDB is unauthenticated for this private development setup. Use a trusted single-user machine. Stop any portable servers using these ports before starting Compose.

```powershell
docker compose up -d
docker compose exec postgres pg_isready -U repair -d postgres
docker compose exec mongo mongosh --quiet --eval "db.runCommand({ping:1})"
python demo.py seed
python demo.py call 9
```

Press 1 then type `Fridge cooling nahi ho rahi, near Lotus School, 2 pm`. Enter q to exit. Try `python demo.py call 5`, press 3, enter `AC leaking, near City Mall, 9 am`, then choose 16. The app shows graph transitions and JSON for each turn. Empty input simulates no answer. Retry manually once. Start a fresh seed after midnight IST.

**Reset behavior.** seed, case, demo and trace recreate the dedicated repair_demo SQL schema and clear its MongoDB calls. Each case runs independently. Tests reset repair_test. Never point this demo at customer systems.

```powershell
python demo.py case 6
python demo.py demo
python demo.py history 10
python demo.py board
python -m pytest -v --junitxml=results.xml
python report.py results.xml
python demo.py results
docker compose down
```

Run report immediately after a full demo and tests. It updates the test table and saved document from actual data. Run `case 1` through `case 8` in assignment order. Cases 9–12 show bilingual input, cancellation, acceptance and retrieval. Run `python demo.py call 11 accept` after case 10 to observe acceptance without a reset.

## Design and data

[Graph](FLOW.md) · [One-page integration design](Integration.pdf) · [Integration notes](INTEGRATION.md) · [Interview guide](INTERVIEW_GUIDE.md) · [Walkthrough and rubric](DEMO.md)

- LangGraph executes one turn per event. SQL stores state between turns. The caller handles the keypad and suppression. Detail collection uses validated fields, clarification and FAQ retrieval. The decision node checks capacity, moves bookings and issues offers. The handoff node stops automation and records the reason.
- PostgreSQL owns customers, visits, technicians, waiting, schedule and responses. Related changes commit together. See [DDL](schema.sql) and [tomorrow by technician](schedule.sql). The schedule includes holds. Dispatch only confirmed rows. Opt-out keeps capacity on hold pending staff review. A cancellation releases the slot. A waiting customer must explicitly accept before allocation. A late acceptance can lose the opening.
- MongoDB calls stores variable transcripts, extracted fields, route, snippets and reasons per event. See [actual document](saved-document.json). Sort by at to reconstruct a call. SQL stores a recovery copy in responses.result. If MongoDB is unavailable after commit, restore it and run `python demo.py sync`. An upstream caller must reuse the same UUID with turn() for replay protection.
- A single transaction lock simplifies races for ten visits but also serializes model calls. Each technician handles at most four visits. The prototype omits travel times, skill matching, automated retry timers, offer expiry and a staff resolution UI.

Run these from PowerShell with the containers active

```powershell
"SET search_path=repair_demo;" + (Get-Content -Raw schedule.sql) | docker compose exec -T postgres psql -U repair -d postgres
docker compose exec mongo mongosh repair_demo --quiet --eval 'db.calls.find({status:"human",route:"end"},{visit:1,reason:1})'
```

## Model and trace settings

Offline mode uses conservative pattern matching and exact FAQ snippets. Comma-separated problem, landmark and time work best. It can miss paraphrases, mixed intents, negations and complex times. Empty fields stay null. The ten [training pairs](examples.jsonl) are examples only.

Free live mode was verified with Qwen2.5-1.5B-Instruct Q4_K_M and llama.cpp b13721 on Windows CPU. Start llama-server with `-m qwen.gguf --alias qwen-local --host 127.0.0.1 --port 18089 -c 2048 -np 1 -t 4 --no-webui` using the [publisher weights](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). Set MODE=live, LLM_PROVIDER=local, REPAIR_TRACE_SANDBOX=1 and LANGSMITH_TRACING=false. No model key is required. Run `python demo.py trace-local` for a nested model call and injected failure, or case 12 for the inspection FAQ. Both reset only repair_trace with these settings. The small model can still misread unfamiliar wording.

Hosted inference is optional and can incur provider fees. With authorized API access set MODE=live, OPENAI_API_KEY and OPENAI_MODEL to a chat model supporting function calling. No model is selected by default. Run case 12 for extraction and evidence-based answering. LangChain validates Details and restricts generated answers to the retrieved sentence. Missing evidence or a model failure triggers review. No hosted call was verified in this build.

For AWS US workspaces set LANGSMITH_ENDPOINT=https://aws.api.smith.langchain.com and LANGSMITH_WORKSPACE_ID to your workspace UUID. For LangSmith set LANGSMITH_API_KEY, LANGSMITH_TRACING=true and LANGSMITH_PROJECT=repair-mock in .env. Run `python demo.py trace`. Offline mode can trace the graph without paying for inference. Live mode also records model spans. The command checks a confirmation and deliberately invokes the graph with missing visit context to create a real failed graph run. It checks the local pair, flushes tracing and reads back remote statuses. A business handoff is a successful graph execution. Remote read-back verified the successful 14:00 booking with a nested model call and the deliberately injected KeyError. The public review links are above.

Open both runs in the project, inspect the inputs, outputs and error, and share only the two synthetic traces using LangSmith’s sharing controls. Verify reviewer access before submitting. Never paste .env, credentials or real contact details into prompts or trace metadata. Remove tracing settings after recording.

