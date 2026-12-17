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
| `04_per_minute_averages.sql` | Per-minute averages of RPM, current and vibration |
| `05_gaps.sql` | Gaps longer than 1.5 s between readings, per fan |
| `06_column_vs_payload.sql` | Rows where a typed column disagrees with `payload`. Should be 0 |
## Notes

- The data so far is **test data**: the rig is not yet fixed in place and the hub sensor mount is loose. `04` uses fixed time windows for the test sweep. These will change once a controlled baseline is recorded.
- `05` cannot tell an outage from the rig being switched off: a gap shows that data is missing, not why.