# Implementation checklist

| Area | State | Evidence and outstanding work |
| --- | --- | --- |
| Six role portals | Implemented for core workflow | Live Chromium test exercised all six accounts and result visibility |
| Booking and assignment | Implemented, tested in SQLite | Slot capacity, cancellation, rescheduling and collector conflicts. Qualifications, shifts, service zones and full vehicle planning remain open. |
| Routes and GPS | Partial | Deterministic grid ordering preserves chronological windows and reports baseline distance. Street routing, live GPS, OR-Tools VRPTW and maps remain open. |
| Custody, quality and laboratory | Implemented for synthetic workflow | Consent, role-scoped handover and receipt, receipt barcode, hold, quality release, rejection, draft and publication. Full incident management, inventory, storage and corrective action modules remain open. |
| Mobile | Source included | Flutter login, scan UI and persisted sync queue. SDK, APK, device, mobile restart recovery and camera testing remain open. |
| Telemetry | REST path tested | Synthetic samples, deduplication, stale warnings and holds. ESP32 Wokwi serial demo included. MQTT, telemetry signature enforcement, broker and calibrated physical sensor verification remain open. |
| ML | Integrated and tested for synthetic scenarios | The web Model Lab calls forecast, delay and anomaly through the authenticated backend. Real operational calibration and lifecycle management remain open. |
| Analytics | Operational dashboard, warehouse and exports tested | Live KPIs, Bronze/Silver/Gold snapshot, DuckDB and PostgreSQL publishing, CSV/Excel, DAX and Power BI report guide. Airflow, dbt, MinIO, Spark and native PBIX remain open. |
| Integration | Pending | MedBridge AI and RevenueGuard adapters, billing, notifications beyond in-app result availability. |
| Authentication | Scoped cookie sessions tested | Tenant and role gates, CSRF and duplicate command protection. MFA, password recovery, external identity, complete user lifecycle and security review remain open. |
| Deployment | Configured | Windows scripts and PostgreSQL Compose included. Windows, PostgreSQL and container runtime verification remain open. |
