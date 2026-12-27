# Queries

SQL queries on the `fanrig` database. Each file is one query, with a comment on the first line saying what it shows.

## How to run

With the Docker stack running, from the repo root:

```
docker exec -i timescaledb psql -U rig -d fanrig < db/queries/01_rows_per_duty.sql
```

`psql` runs inside the container, which cannot see this folder, so the file is fed in from the Mac with `<`.

## The queries

| File | Shows |
|---|---|
| `01_rows_per_duty.sql` | How much data was recorded at each duty level, and when |
| `02_rejects_by_type.sql` | How many messages were rejected, by error type |
| `03_latest_reading_per_fan.sql` | The newest reading for each fan, and how old it is |
| `04_per_minute_averages.sql` | Per-minute averages of RPM, current and vibration over the baseline run |
| `05_gaps.sql` | Gaps longer than 1.5 s between readings, per fan |
| `06_column_vs_payload.sql` | Rows where a typed column disagrees with `payload`. Should be 0 |
| `07_up_vs_down.sql` | Up-sweep vs down-sweep averages at each duty level, side by side |
| `08_steps.sql` | Each step of the sweep run: when it started, ended and how long it lasted |

## Notes

- The table holds one baseline run, recorded on 22 Dec 2026 from 10:25:25 to 19:10:26 with `scripts/sweep.sh`: a 0% start hold, then up to 100% and back down to 0%, twice, in steps of 20% duty, 25 minutes per step.
- `04`, `07` and `08` contain fixed times for that run: `04` and `07` a time window, `08` its start time. `07` labels each sweep by the step start times that `08` found. A new run needs new times.
- `05` cannot tell an outage from the rig being switched off: a gap shows that data is missing, not why.