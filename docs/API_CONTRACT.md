# API contract

Version 1. The server is [`meridian/web/server.py`](../meridian/web/server.py). It listens on `127.0.0.1` only, and all data is synthetic.

## Basics

| | |
|---|---|
| Money | whole US cents, in fields that end in `_minor` |
| Rates | basis points, in fields that end in `_bp` (8500 is 85%) |
| Identity | send `X-Meridian-User: <user id>`. Pages use a `persona` cookie instead. The IDs are in [`config/identities.json`](../config/identities.json). They are simulated personas, **not authentication** |
| Bodies | JSON objects of up to 32 KB. An unknown field is refused |
| Errors | `{"error": {"code": "...", "message": "..."}}` |

| Status | Code | Meaning |
|---|---|---|
| 400 | `invalid_request`, `invalid_scenario` | bad field, value or JSON |
| 401 | `unknown_identity` | no known identity |
| 403 | `not_allowed` | wrong role, division or person. More under [Refusals](#refusals) |
| 403 | `not_local` | wrong host name or origin. Use `localhost` |
| 404 | `not_found` | no such case, agent or address |
| 500 | `server_error` | our fault. Send the same request again: one key per case means it cannot pay twice |

Pages: `/` leads to `/agents`. `POST /session` switches persona.

## Routes

Routes are in [`meridian/web/stage24.py`](../meridian/web/stage24.py), and the rules are in
[`s24_desk.py`](../meridian/stages/s24_desk.py). [`test_s24_api.py`](../tests/integration/test_s24_api.py) checks them over HTTP.

| | |
|---|---|
| Owner | Agent operations manager (simulated) |
| Base path | `/api/v1/stage24` |
| Tenant | the caller's own. `t-fins` works disputes; `t-hosp` has a read-only agent |
| Action key | made by the server, one per case for life: `refund:CASE-000002`. Read it from `GET /cases/{case_id}` |

## Read

| Route | Who | Returns |
|---|---|---|
| `GET /cases?state=` | staff, operator, risk officer | `cases`, `count`, `writes_paused` |
| `GET /cases/{case_id}` | the same | the dispute, request, approvals, who must still approve, receipt, every event, `settlements` (the payment and the settlements near it, for the reviewer's check), `evidence_hash`, `approval` (is it still current, or why not), `agent_mode`, and `sending_by_hand` (who, if anybody) |
| `GET /agents` | the same | agents of the caller's division, with delegations, spending and history |
| `GET /metrics` | the same | completion, escalation, intervention, cost, duplicates and stop conditions for the caller's division |
| `GET /business-case?scenario=` | the same, in `t-fins` only | assumptions, options, break-evens |

## Change something

| Route | Who | Body |
|---|---|---|
| `POST /cases/{id}/start` | analyst | optional `agent_id` |
| `POST /cases/{id}/approve` | reviewer; also a risk officer when the payment is $2,000 or more, even if the refund is smaller. Never the person who asked | `action_key`, `payload_hash`, `evidence_hash`, `reason`, `checked: true`. Both hashes come from `GET /cases/{id}`, and a changed one is refused |
| `POST /cases/{id}/decline` | the same | `action_key`, `reason` |
| `POST /cases/{id}/appeal` | analyst | `reason`. A different reviewer must decide |
| `POST /cases/{id}/revise` | analyst | `action_key`, `amount_minor`, `reason`. Makes earlier approvals stale |
| `POST /cases/{id}/execute` | analyst, operator | `action_key`, `amount_minor`, `account_ref`, optional `currency` |
| `POST /cases/{id}/take` | analyst, operator | `action_key`. "I will send this one by hand." Needs a current approval |
| `POST /cases/{id}/confirm` | the person who took it, or an operator | `action_key`. Recorded only if the provider has a receipt |
| `POST /cases/{id}/give-back` | the same | `action_key`, `reason`. If the provider does have a receipt, the refund is recorded instead |
| `POST /agents/{id}/mode` | `may_send`: risk officer. `drafts_only`: anyone who works with the agent | `mode`, `reason` |
| `POST /agents/{id}/delegate` | analyst, in their own name | `hours` (1 to 168) |
| `POST /agents/{id}/suspend` | anyone who works with the agent | `reason` |
| `POST /agents/{id}/reinstate` | risk officer | `reason` |
| `POST /agents/{id}/retire` | operator, risk officer | `reason`. Cannot be undone |
| `POST /recover` | operator of `t-fins` | none |
| `POST /scenarios` | staff of `t-fins` | `changes` |
| `POST /simulate` | operator of `t-fins`. **Demo only** | `action`: `provider_down`, `provider_up`, `use_up_allowance`, `crash_after_payment`, or `advance` with `hours`. For the person who took a case: `provider_screen` with `case_id`, which stands in for the provider's own screen |

`execute` answers 201 the first time and 200 with `replayed: true` and the same receipt every time after that.

## Refusals

| Status | Code | When |
|---|---|---|
| 403 | `not_allowed` | no approval, a stale or expired one, records changed since the approval, expired delegation, suspended or retired agent, allowance used up, daily limit reached, an agent that only drafts, another division, wrong role. The message lists every reason |
| 409 | `provider_conflict` | the provider already holds this key for a different refund. Run recovery |
| 409 | `action_key_conflict` | the same key with another amount, account or currency |
| 409 | `invalid_state` | for example another worker or person has the case, or the provider has no receipt yet. Nothing was sent |
| 502 | `worker_crashed` | the demo's simulated crash. The refund may have been paid. Run recovery |
| 503 | `writes_paused` | the provider is down, or it is back and nobody has run recovery. Safe to repeat |

If `execute` times out, send the same body again. It cannot pay twice.

## Export files

In `exports/stage-24/`, schema version 1.0, with a checksum per file in `manifest.json`.

| File | Schema |
|---|---|
| `action_requests.json`, `receipts.json`, `recovery_timeline.json` | `stage-24-action-requests`, `stage-24-receipts`, `stage-24-recovery-timeline` |
| `agent_registry.json` | `stage-24-agent-registry` |
| `workflow_metrics.json` | `stage-24-workflow-metrics` |
| `representative_tasks.json` | `stage-24-representative-tasks` |
| `decisions.json`, `evidence.json` | `stage-24-decisions`, `stage-24-evidence` |

[`test_stage_24_export.py`](../tests/contracts/test_stage_24_export.py) checks every file against its schema and holds small readers that join them.
