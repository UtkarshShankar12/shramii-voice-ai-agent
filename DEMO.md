# Three-minute walkthrough

| Time | Screen and narration |
|---|---|
| 0:00–0:10 | Show the menu. “Ten visits have reservations. Only agreed appointments can go to dispatch.” |
| 0:10–0:30 | Show invalid input and silence. Explain the two-attempt limit and retained holds. |
| 0:30–0:50 | Show schema.sql and the technician slot key. Follow the reversal after key 1. |
| 0:50–1:10 | Contrast vague timing with a full 09:00 request. Show the available alternatives. |
| 1:10–1:40 | Show the safety handoff, unsupported price and opt-out. Point out how the actions differ. |
| 1:40–2:00 | Read the Hinglish confirmation. Show the JSON fields and normalized 14:00 hour. |
| 2:00–2:20 | Cancel visit 1. Visit 11 gets an offer. Show the later explicit acceptance. |
| 2:20–2:30 | Show the inspection answer with its source. Explain why this cannot price an entire repair. |
| 2:30–2:50 | Show the SQL schedule and MongoDB human query. Open the saved safety event. |
| 2:50–3:00 | Show the test report. Identify offline mode and mention the race test. |

## Recording and submission

- The accompanying silent video uses saved offline output. To record a live walkthrough, use a wide UTF-8 terminal, disable notifications and close .env. Run demo once and prepare history 6, history 10, board and results in separate terminals.
- Show the menu and path, one actual document, both queries and the confirmed versus held distinction. Keep all personal information off screen. Check playback and duration.
- The README links to two verified public traces. The failure is a deliberate missing-context test with local file paths removed.
- Check repository visibility, README links, integration page, examples and video access. Submit only after reviewing the package and the employer’s email. No publication or email is automatic.

## Rubric checklist

| Marks | Evidence | Status |
|---|---|---|
| Logic and tests · 30 | RESULTS.md, test_system.py, case 1–8 plus concurrency and replay | Offline suite passed |
| Working flow · 25 | demo.py demo, history, board and accompanying video | Verified with local servers |
| LangGraph, RAG, databases · 20 | agent.py, language.py, faq.json, SQL files and saved-document.json | Offline suite, live Qwen and hosted success and error traces verified |
| Integration design · 15 | Integration.pdf and INTEGRATION.md with APIs, events, storage and recovery | Included |
| Clarity and docs · 10 | README, FLOW, interview guide, examples.jsonl and this script | Included |

These are assessment weights. Only the employer assigns a score.

