# API reference

Generated from the app by `python scripts/gen_api_docs.py`. Interactive version: `/docs` on a running server.

## GET `/`

## GET `/health`

## GET `/candidates`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `actor` | query | no | string |

## POST `/candidates`

Body (application/json): `text`, `name` (optional), `id` (optional)

## DELETE `/candidates`

Empty the active pool. Saved rows are archived, never deleted.

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `actor` | query | no | string |

## GET `/candidates/duplicates`

Likely duplicates (same email or phone, or same name and near-identical text), for a person to merge.

## GET `/candidates/{cid}`

Parsed profile with skill evidence, for the reviewer. The view is logged.

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `cid` | path | yes | string |
| `actor` | query | no | string |

## POST `/candidates/upload`

Body (multipart/form-data): `files`

## POST `/samples/load`

## POST `/match`

Body (application/json): `text`, `title` (optional), `must_have` (optional), `min_years` (optional), `top_k` (optional), `include_filtered` (optional), `weights` (optional)

## POST `/rediscover`

Rank everyone saved from earlier jobs and uploads against a new job. Archived people are left out.

Body (application/json): `text`, `top_k` (optional), `exclude_source` (optional)

## POST `/match/upload`

Body (multipart/form-data): `job`, `must_have` (optional)

## GET `/search`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `q` | query | yes | string |
| `top_k` | query | no | integer |
| `actor` | query | no | string |
| `field` | query | no | string/null |
| `level` | query | no | string/null |
| `min_years` | query | no | number/null |
| `location` | query | no | string/null |

## GET `/search/options`

## POST `/decisions`

Body (application/json): `job_id`, `application_id`, `decision`, `reviewer`, `reason` (optional), `reason_code` (optional)

## GET `/decisions`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `job_id` | query | no | string/null |

## GET `/decisions/explanation`

Why one person was ranked and decided as they were: the score the reviewer saw, its points, and the decision.

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `job_id` | query | yes | string |
| `application_id` | query | yes | string |

## POST `/outcomes`

Body (application/json): `job_id`, `application_id`, `outcome`, `recorded_by`

## GET `/outcomes/export`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `format` | query | no | string |

## POST `/groups`

Body (multipart/form-data): `file`, `actor`

## GET `/reports/bias`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `attribute` | query | yes | string |
| `job_id` | query | no | string/null |
| `decision` | query | no | string |
| `format` | query | no | string |

## GET `/audit`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `limit` | query | no | integer |
| `since` | query | no | number/null |
| `until` | query | no | number/null |
| `format` | query | no | string |

## GET `/people/{application_id}/data`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `application_id` | path | yes | string |
| `actor` | query | no | string |

## POST `/people/{application_id}/archive`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `application_id` | path | yes | string |

Body (application/x-www-form-urlencoded): `actor`, `reason`

## GET `/audit/verify`

## GET `/decisions/reason-codes`

## GET `/reports/disagreements`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `job_id` | query | no | string/null |
| `format` | query | no | string |

## GET `/reports/ranking-bias`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `attribute` | query | yes | string |
| `job_id` | query | yes | string |
| `top_n` | query | no | integer |
| `format` | query | no | string |

## GET `/reports/proxies`

Which uploaded columns the AI ranking differs by, worst first.

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `job_id` | query | yes | string |
| `top_n` | query | no | integer |

## GET `/ats/{name}/jobs`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `name` | path | yes | string |

## GET `/weights/default`

## POST `/ats/rank/background`

Start an ATS sync and ranking off the request path (one worker). Poll GET /jobs/{id}.

Body (application/json): `ats`, `job_id`, `write_back` (optional), `incremental` (optional), `approval` (optional), `actor` (optional)

## POST `/webhooks/{ats}`

An ATS event (new or changed application) starts an incremental re-rank of that job in the background.

Signed with JETTY_MATCH_WEBHOOK_SECRET: Greenhouse sends `Signature: sha256 <hex>`; other senders may use
`X-Jetty-Signature: <hex>`, both an HMAC-SHA256 of the raw body. Unsigned or wrongly signed calls are refused.
The job id is read from Greenhouse's payload.application.jobs[0].id, or a top-level job_id.

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `ats` | path | yes | string |

## GET `/jobs/{jid}`

| Parameter | In | Required | Type |
| --- | --- | --- | --- |
| `jid` | path | yes | string |

## POST `/ats/rank`

Body (application/json): `ats`, `job_id`, `write_back` (optional), `incremental` (optional), `approval` (optional), `actor` (optional)

