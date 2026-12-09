# Verification

| Check | Result |
| --- | --- |
| Django workflow and data export tests | 6 passed |
| Chromium end-to-end web scenario | 1 passed across all six roles |
| TypeScript and Vite production build | Passed |
| FastAPI synthetic model API checks | 5 passed |

The browser case exercises booking, consent, assignment, collection, handover, simulated excursion, receipt, authorized release, draft, result publication and patient notification. Django tests verify replay deduplication, booking limits, tenant isolation, CSRF, missing-data warning and export reconciliation. The React frontend and Django backend communicate through the local application APIs.

The [booking benchmark](benchmark.json) measures sequential in-process Django API calls against file-backed SQLite. With 1,000 simulated bookings it measured 3.46 seconds, 4.51 ms p95 and zero failed bookings. This does not measure network latency or real clinical throughput.

The [model report](model-report.json) records an independent temporal split of generated workload data. Synthetic demand MAE was 3.82 appointments and delay MAE was 3.31 minutes. The model scores describe simulator behavior only.

Linux executed the backend, web and model checks. Windows launch, the PostgreSQL Compose stack, the Android field application and Wokwi were not executed in this environment. Flutter, Dart and Docker commands were unavailable here.

## Analytics and AI update

The updated Django suite passed eight tests. The browser scenario checked dashboard access and called all three model endpoints through the authenticated web application before running the booking-to-publication workflow. A representative snapshot combines that scenario with 58 generated historical appointments. PostgreSQL accepted the Gold tables and idempotent replay, and its 59 appointment records, 46 specimen records and one telemetry record reconciled to the DuckDB snapshot. PostgreSQL was exercised independently on Linux using an embedded test server. Native Power BI Desktop and the complete Compose deployment were unavailable here.
