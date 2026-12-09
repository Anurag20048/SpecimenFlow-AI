# Analytics and AI

## Use the web application

Run the Windows setup again after updating an earlier copy. Setup installs the analytics dependencies and trains the reproducible synthetic model. The normal launcher starts Django, Vite and the FastAPI model service. The model service runs locally.

- Sign in as Admin, Dispatch, Lab or Quality and open **Analytics**. Filter by scheduled date in UTC. The page uses the workspace database for counts, joined tables and trends.
- Sign in as Admin, Dispatch or Quality and open **Model Lab**. Enter a simulated weekday and zone to estimate demand, a distance, workload and hour to estimate delay, or a synthetic reading to calculate an anomaly score.
- The authenticated Django API validates finite numeric inputs and proxies only the three supported actions to the configured FastAPI service. Predictions use simulated data and cannot write a quality decision.

### KPI definitions

| KPI | Definition |
| --- | --- |
| Appointments | Current records scheduled within the selected UTC dates, including cancellations |
| Appointment completion | Collected appointment records divided by non-cancelled appointment records |
| Received specimens | Specimen records currently in received, accepted or rejected stage |
| Specimen rejection | Rejected specimens divided by accepted plus rejected specimens |
| Active quality holds | Held specimens currently in transport or received |
| Simulated excursions | Excursion events linked to the selected scheduled visits |
| Available phlebotomists | Current active and available phlebotomist accounts in the tenant |
| Mean transport minutes | Time between the first recorded handover and receipt |
| Mean lab turnaround minutes | Time between the first recorded receipt and publication |

Collection offsets describe the difference from the scheduled start rather than an SLA outcome. Metrics with unavailable timing events stay blank.

## Generate an analytics snapshot

For a richer demo, run `python manage.py seed_analytics_history` after initializing the demo accounts. This explicitly adds 14 days of historical synthetic workflows and can be rerun for the same anchor without duplicating those appointments.

Use the same database configuration and signing key as the app. From the project root:

```sh
python manage.py export_analytics synthetic-lab exports/run-001
```

Choose a new destination for each snapshot. The command stages files and publishes the directory only after the warehouse and workbook finish. It scopes source reads to one organization and releases the operational database transaction before building the warehouse. Snapshot files contain identifiers, status and timing data for the synthetic workspace. They exclude result text, patient names and credentials.

| Output | Contents |
| --- | --- |
| `bronze/` | JSONL records with stable source identifiers and UTC timestamps |
| `silver/` | Existing compatibility CSV exports and a quarantine file for duplicate keys or missing logical references |
| `specimenflow.duckdb` | Physically stored Silver and Gold models for local SQL |
| `gold/` | Fact and dimension CSV exports, an Excel workbook, compatibility counts and the warehouse manifest |

The included [sample snapshot](../analytics/sample_snapshot/) comes from the browser scenario. Use the [Power BI guide](../analytics/powerbi/README.md) to build the report, and [measures.dax](../analytics/powerbi/measures.dax) for calculation definitions.

### Publish to a PostgreSQL warehouse

Configure `SPECIMENFLOW_WAREHOUSE_DSN` as a psycopg connection string to a reporting database you control, then run:

```sh
python -m analytics.publish_postgres exports/run-001
```

The publisher uses a transaction and per-schema advisory lock to refresh the Gold tables together. Replaying the same snapshot or an older one leaves the newer committed data in place. Each organization gets its own schema, so restrict reporting database access by schema. Use only snapshots you generated locally.

## Models and boundaries

The forecasting and delay models use a simulated temporal split. The sensor model learns the distribution of generated normal readings and evaluates with generated anomalous examples. Scores describe performance on those samples. Real workload calibration, route SLA metrics, revenue measures, Airflow/dbt orchestration and Power BI Desktop validation remain outside this update.
