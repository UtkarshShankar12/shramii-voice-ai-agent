# Integration design | Booking platform

**Ownership.** The platform owns customer consent and published appointments. The agent owns conversation events and proposes changes. Only the platform’s committed version can authorize dispatch.

```mermaid
flowchart LR
  B[Booking platform] -->|booking.changed| I[Verified inbox]
  T[Phone simulator] -->|call.response| I
  I --> G[Graph worker]
  G --> P[(SQL + outbox)]
  P --> M[(MongoDB)]
  P --> W[Delivery worker]
  W -->|conditional update| B
  W -->|handoff.created| H[Human queue]
  H -->|review.resolved| I
```

| Boundary | Contract and recovery |
|---|---|
| Import | GET /visits?date=YYYY-MM-DD plus GET /capacity and /waitlist. Store Asia/Kolkata date, consent, technician windows and platform version. Check consent again before dialing. |
| Inbound | POST /hooks/events with event_id, visit_id, version, type, occurred_at and payload. Verify signature and timestamp. Insert unique event_id into a durable inbox before 202. Reject conflicting duplicates. Ignore stale versions. |
| Decide | Lock the affected slots in fixed order. Commit customers, visits, waiting, schedule, responses and an outbound event together. Enforce unique technician/date/hour and one assignment per visit. Keep offers pending until explicit acceptance. |
| Publish | PATCH /visits/{id} with If-Match and Idempotency-Key. On 409/412 refresh availability and ask again. Send signed schedule.updated or handoff.created webhooks only after commit. |
| Failures | Use a 3 s connection and 10 s response timeout. Retry transient failures with jitter after 1, 4 and 16 s. After ambiguous timeout, query by event ID first. Quarantine malformed events. Alert on exhausted retries. Never redial due to delivery retry. |
| Review | Immediately block dispatch for hazards or uncertainty. A supervisor acknowledges urgent tickets, verifies consent and records resolution with reviewer ID and version. Opt-out always blocks dialing. |
| Audit | Mirror event IDs to MongoDB calls with transcript, JSON and reason. Redact contact details before tracing. Monitor lag, conflicts and overdue reviews. Every 15 minutes compare platform versions, assignments and document IDs. Replay missing projections and queue divergent bookings for review. |

This is a proposed integration. The local simulator implements the booking transaction and replayable response log. It makes no platform or telephony requests.
