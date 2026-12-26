# One graph invocation per reply

```mermaid
flowchart TD
    S[Load locked visit and response history state] --> A{Calling}
    A -->|suppressed| E[End]
    A -->|first invalid or unanswered| P[Save]
    A -->|retry exhausted| H[Human handoff]
    A -->|cancel, opt out or accept offer| C{Decision}
    A -->|1, 3 or speech text| B{Details}
    B -->|ask or clarify| P
    B -->|hazard, reversal or unresolved| H
    B -->|question| R{Retrieve FAQ}
    R -->|supported| P
    R -->|insufficient evidence| H
    B -->|complete and authorized| C
    C -->|no agreement| H
    C -->|assign, offer, suppress or suggest| P
    H --> P
    P --> E
    E --> X[Commit response and SQL changes]
    X --> Y[Upsert MongoDB event]
```

A new reply starts again at Calling with persisted visit state. A duplicate UUID returns the previous result before graph invocation. Suppressed attempts log the blocked request with no outbound message.
