CREATE TABLE dim_service AS SELECT * FROM silver_services;
CREATE TABLE dim_collector AS SELECT * FROM silver_collectors;
CREATE TABLE dim_date AS
    SELECT DISTINCT CAST(scheduled_utc AT TIME ZONE 'UTC' AS DATE) AS date
    FROM silver_appointments;

CREATE TABLE fact_appointments AS
SELECT a.*, CAST(a.scheduled_utc AT TIME ZONE 'UTC' AS DATE) AS date,
    e.first_collection AS collected_at,
    CASE WHEN e.first_collection IS NOT NULL
        THEN date_diff('second', a.scheduled_utc, e.first_collection) / 60.0 END AS collection_offset_minutes
FROM silver_appointments a
LEFT JOIN (
    SELECT appointment_id, min(occurred_at) AS first_collection
    FROM silver_events WHERE kind = 'collect' GROUP BY appointment_id
) e USING (appointment_id);

CREATE TABLE fact_specimens AS
SELECT s.*, s.appointment_id AS specimen_key, a.service_id, a.collector_id, a.date, a.collected_at,
    e.handed_over_at, e.received_at, e.published_at,
    CASE WHEN e.received_at >= e.handed_over_at
        THEN date_diff('second', e.handed_over_at, e.received_at) / 60.0 END AS transport_minutes,
    CASE WHEN e.published_at >= e.received_at
        THEN date_diff('second', e.received_at, e.published_at) / 60.0 END AS lab_turnaround_minutes
FROM silver_specimens s
JOIN fact_appointments a USING (appointment_id)
LEFT JOIN (
    SELECT appointment_id,
        min(occurred_at) FILTER (WHERE kind = 'handover') AS handed_over_at,
        min(occurred_at) FILTER (WHERE kind = 'receive') AS received_at,
        min(occurred_at) FILTER (WHERE kind = 'publish') AS published_at
    FROM silver_events GROUP BY appointment_id
) e USING (appointment_id);

CREATE TABLE fact_specimen_events AS
SELECT e.event_id, e.appointment_id, a.date, e.kind, e.occurred_at
FROM silver_events e JOIN fact_appointments a USING (appointment_id);

CREATE TABLE fact_telemetry AS SELECT * FROM silver_readings;
