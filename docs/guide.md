# SpecimenFlow demo and operations

## Complete demo

1. Sign in as `patient`. Go to **Appointments** and book an available service. Inspect it and confirm synthetic consent.
2. Sign in as `dispatch`. Inspect the appointment and assign a collector. Leaving the selection blank enables automatic assignment. The engine excludes unavailable users and collectors already assigned in the slot, then selects the one with the fewest active assignments.
3. Sign in as `collector`. Inspect the assignment and confirm synthetic identity verification. Enter a demo barcode such as `SF-DEMO123456` or let the server generate one. Confirm handover with `demo-sensor`.
4. Sign in as `quality`. Open **Sensor monitor** and record a fictional value of 50, then 90. The second synthetic signal creates a hold. A newly paired device without a recent reading displays a missing-data warning.
5. Sign in as `lab`. Receive the specimen using its exact barcode. Acceptance is unavailable during a hold.
6. Sign in as `quality`, open the received appointment and release the hold with a written justification. As `lab`, accept it and enter a synthetic result.
7. As `quality`, publish the result. As `patient`, inspect the appointment and check **Notifications**.

The coordinate grid and alert bands are fictional simulation inputs. Use the workflows with synthetic records.

## Local setup outside Windows

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix web ci
.venv/bin/python scripts/local.py setup
.venv/bin/python scripts/local.py start
```

The launcher stores a development signing key in an ignored local configuration file. The demo password is passed to initialization and is stored in Django's user database as a password hash. For an operations export from a local shell, set `SPECIMENFLOW_SECRET` to the value from the local configuration and run:

```sh
python manage.py export_analytics synthetic-lab exports/run-001
```

Import both Gold CSV files with Power BI Desktop. Bronze contains scoped event IDs, types and timestamps. Silver contains appointment and specimen outcomes and can be joined on appointment ID. Gold includes grouped counts and a JSON reconciliation summary.

## PostgreSQL containers

Copy `.env.example` to `.env`. Set unique values for the signing key, synthetic workspace password and PostgreSQL password. Run `docker compose up --build`, then open [http://127.0.0.1:5190](http://127.0.0.1:5190). The Docker configuration publishes the website locally and keeps the API and database on the internal network. Stop with `docker compose down`.

## Optional CPU model API

From the project directory:

```sh
python -m pip install -r intelligence/requirements.txt
cd intelligence
python train.py
python -m uvicorn app:app --port 8091
```

Open [http://127.0.0.1:8091/docs](http://127.0.0.1:8091/docs) for forecasting, delay and anomaly endpoints. The trainer generates a local Joblib artifact from simulated data. Use the bundled trainer to create that artifact. The models are separate from automated appointment assignment and quality decisions.

## Android client

With Flutter, the Android SDK and an emulator installed:

```sh
cd mobile
flutter create --platforms=android --project-name specimenflow_field .
flutter pub get
flutter run --dart-define=API_URL=http://10.0.2.2:8090/api
```

Run the backend on the emulator host. The provided debug Android manifest supports the local emulator connection. Authenticate as `collector`, fetch assigned visits online, then queue collection offline using an already loaded visit. Reconnect and tap **Sync queued work**. For a visit already marked collected, the menu can queue a device handover. Commands persist locally and retain stable idempotency UUIDs across retries. App startup still requires online authentication, and the backend validates the workflow state on synchronization. The APK and camera flow require testing on an Android environment.

## IoT demonstration

Create an ESP32 Wokwi project and copy `iot/wokwi/sketch.ino` and `diagram.json` into it. The serial log prints synthetic readings. Holding the pushbutton changes the simulated signal. To exercise the actual backend, submit the reading through Sensor monitor or run:

```sh
python simulators/telemetry.py DEVICE_ID --excursion
```

Replace `DEVICE_ID` with the relevant entry from an authenticated `GET /api/directory` response. This uses the REST adapter and prompts for the quality account password.

## Verification commands

```sh
python manage.py test logistics
npm --prefix web run build
(cd web && npx playwright install chromium)
python scripts/browser_test.py
python scripts/benchmark.py
```

Set `SPECIMENFLOW_SECRET` to a local test key for the direct Django test and schema commands. The browser runner uses its own generated credentials and temporary database. It uses local ports 8090 and 5190. Stop an existing SpecimenFlow session before running it.
