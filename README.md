# SpecimenFlow AI

SpecimenFlow AI is a synthetic healthcare logistics workspace for coordinating mobile appointments, recording custody, reviewing simulated sensor exceptions and publishing synthetic laboratory reports. Six role-based portals share a Django REST backend. The React web app runs on Windows with SQLite, and an optional Compose configuration uses PostgreSQL.

![Operations overview](docs/operations-overview.png)

## Run on Windows 11

Install Python 3.10+ with the Windows `py` launcher and Node.js 22+. Extract the source, then run these commands in Command Prompt inside the project folder.

```bat
setup_windows.bat
start_windows.bat
```

Choose a password of at least 14 characters at setup. The local seed command initializes the six demo usernames with this password. Open [http://127.0.0.1:5190](http://127.0.0.1:5190). Stop the app with **Ctrl+C** in the launcher window.

| Username | Workflow |
| --- | --- |
| `patient` | Book, reschedule and cancel an appointment, confirm synthetic consent, read notifications and published results |
| `dispatch` | Assign a collector manually or automatically, inspect route ordering and workload metrics |
| `collector` | Verify synthetic identity, record collection with a generated or entered barcode, and hand over the specimen |
| `lab` | Verify the receiving barcode, accept or reject a specimen, and draft a synthetic result |
| `quality` | Monitor simulated telemetry, release quality holds with justification, and publish approved results |
| `admin` | Create workspace accounts, slots, services and devices, and export operations counts |

The API health endpoint is [http://127.0.0.1:8090/api/health](http://127.0.0.1:8090/api/health). See the [demo and operations guide](docs/guide.md) for a complete six-role walkthrough, exports, Docker and model commands.

To populate the dashboard with historical synthetic visits after setup:

```bat
.venv\Scripts\python scripts\local.py seed-history
```

## Components

| Directory | Contents |
| --- | --- |
| `logistics/` | Django models, migrations, tenant and role authorization, workflow rules, API tests, export commands |
| `web/` | React and TypeScript interface, browser acceptance scenario |
| `mobile/` | Flutter field client source, local pending-command queue and camera barcode screen |
| `iot/wokwi/` | ESP32 synthetic serial telemetry sketch and Wokwi diagram |
| `intelligence/` | Separate FastAPI service for synthetic demand, delay and anomaly models |
| `simulators/` | Authenticated REST telemetry sender |
| `scripts/` | Local launcher, browser test launcher and booking benchmark |
| `docs/` | Walkthrough, scope, benchmark, model evaluation and verification results |

### Data flow

```mermaid
flowchart TD
    A["Patient booking and consent"] --> B["Dispatch assignment"]
    B --> C["Collection and custody"]
    C --> D["Laboratory receipt"]
    C --> E["Simulated sensor signal"]
    E --> F["Quality hold review"]
    F --> D
    D --> G["Result draft"]
    G --> H["Quality publication"]
    H --> I["Patient notification"]
```

The [analytics guide](docs/analytics.md) covers the live dashboards, Model Lab, DuckDB and PostgreSQL reporting, and Power BI exports.
See [verification](docs/verification.md) and the [implementation checklist](docs/scope.md).

**Author:** Anurag Pareek
