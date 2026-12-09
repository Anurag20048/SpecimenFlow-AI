# SpecimenFlow Power BI report

Use `analytics/sample_snapshot/gold/specimenflow-analytics.xlsx` for a reproducible walkthrough, or use a fresh warehouse export. The supplied workbook is a dataset for Power BI Desktop, and the measures file provides the report calculations.

## Import a snapshot

1. In Power BI Desktop choose **Get data → Excel workbook**. Open the Gold workbook and select its seven worksheets. Use the first row as headers when Power Query prompts.
2. Set all ID columns to consistent types across each relationship. Use Whole number for `service_id` and `collector_id`. Keep `appointment_id` and `specimen_key` as text. Set `date` columns to Date, elapsed minutes to Decimal number, and `quality_hold` and `published` to True/False. Normalize ISO timestamp columns to Date/time/timezone in Power Query.
3. Use single-direction many-to-one relationships from each fact to its dimensions. Add `dim_date[date]` to all three appointment-related facts, `dim_service[service_id]` to the appointment and specimen facts, and `dim_collector[collector_id]` to those two facts. Keep `fact_telemetry` independent. Its samples are keyed by device and timestamp.
4. Create each measure in [measures.dax](measures.dax) separately. Format the two rates as percentages. Use blanks for undefined denominators.
5. Save the report as a local PBIX in Power BI Desktop.

You can also import the Gold CSV files individually. With CSVs, Power Query may need explicit column types because a snapshot can contain empty values.

## Report pages

| Page | Visuals |
| --- | --- |
| Operations | Appointment date and service slicers, cards for appointments, collected and completion rate, line chart of appointment counts by date |
| Workforce | Bar chart of appointment counts by collector ID, collected counts by collector, and date and service slicers |
| Logistics and quality | Cards for specimens in transport, active holds and simulated excursions. Plot transport minutes by scheduled date. |
| Laboratory | Cards for acceptance, rejection, published results and mean lab turnaround. Show specimen stage by service. |
| Telemetry | Line chart of simulated values by telemetry timestamp, with device ID slicer |

The default appointment date is the scheduled UTC date. Collectors, transport and lab measures describe the current snapshot. Missing timestamps remain blank. The simulated excursion cadence and model evaluation are synthetic. Revenue, shift utilization and on-time delivery require upstream business records or SLA targets before measures can be defined.

## PostgreSQL connection

Publish the Gold tables using the command in [the analytics guide](../../docs/analytics.md). In Power BI Desktop choose **Get data → PostgreSQL database**, enter the reporting database server and name, and select the seven tables from the organization-specific `sf_<slug>` schema. Use a database account with read access to that schema. The publisher account needs to create the schema and write its tables. Use a database connection configured for your organization's security requirements.
