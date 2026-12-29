# Phase 1: the data pipeline

How readings get from the fan rig into a database, and why it is built this way.

This document is written during the phase. Each section is completed when its part of the system is finished and stable, and updated if a later decision changes it. Decisions are recorded in more detail in [`decisions.md`](decisions.md). Problems and their fixes are in [`build-log.md`](build-log.md).

| Section | Status |
|---|---|
| 1. Overview and architecture | written |
| 2. The rig's messages | written |
| 3. Database schema | written |
| 4. Ingest service | written |
| 5. Results | outline |
| 6. Limitations and next steps | outline |

---

## 1. Overview and architecture

The rig is a PC fan with sensors, controlled by an ESP32. Once a second, the ESP32 sends one message with every reading. The message goes through an MQTT broker to an ingest service, which stores it in TimescaleDB.

```mermaid
flowchart LR
    subgraph Rig
        S[Sensors<br/>ADXL345 · INA219<br/>TMP117 · AHT20 · tach] --> E[ESP32]
    end
    E -- "Wi-Fi · MQTT<br/>rig/fan1/features" --> B[(Mosquitto broker<br/>Docker)]
    B -- "rig/fan1/cmd" --> E
    B --> I[Ingest service<br/>Python]
    I --> D[(TimescaleDB<br/>Docker)]
```

**The parts:**

| Part | What it does | Runs on |
|---|---|---|
| ESP32 + sensors | Samples the sensors, summarises each second, publishes one JSON message | The rig |
| Mosquitto | MQTT broker: receives messages and passes them to subscribers | Docker on my Mac |
| Ingest service | Subscribes to every fan's readings, checks each message, stores it | Python on my Mac |
| TimescaleDB | Postgres with time-series extensions. Stores readings and rejected messages | Docker on my Mac |

`docker-compose.yml` starts the broker and the database together with one command.

**Why MQTT between the rig and the database:** MQTT **decouples** them. The ESP32 only needs to know the broker's address. It does not know the database exists. I can add readers later, such as Kafka in phase 2 or a live UI, without changing the firmware.

**Why one message per second with every reading:** all readings from the same second stay together. A model can then compare vibration, current and RPM at the same moment without lining up separate streams.

**Network and security:**
- The broker is open to the home Wi-Fi, because the ESP32 must reach it. It has no password yet; adding one is planned.
- The database port is bound to `127.0.0.1` only, so it cannot be reached from the network.
- Secrets live in ignored files (`.env`, `secrets.h`). The repo contains example files with placeholders (`.env.example`, `secrets_example.h`).

---

## 2. The rig's messages

### Topics

| Topic | Direction | Content |
|---|---|---|
| `rig/fan1/features` | rig → broker | One JSON message per second with all readings |
| `rig/fan1/status` | rig → broker | `online` on connect (retained). `offline` is the **last will**: the broker publishes it if the rig disappears |
| `rig/fan1/cmd` | broker → rig | A number from 0 to 100 sets the fan duty in % |

`fan1` is the rig's MQTT id. The ingest service subscribes to `rig/+/features`, where `+` matches any one topic level, so new fans are picked up without a code change.

**A limit of the last will:** the broker sends it only when it notices the rig is gone, after the keepalive timeout (about 20 s). If the broker itself stops, no last will is sent. The ingest service must also detect silence on its own (see the connectivity status in `decisions.md`).

### Example message

```json
{"uptime_ms":21467772,"duty":0,"rpm":0,"current_ma":6.2,"bus_v":12.32,
 "hub_c":24.71,"airflow_c":23.63,"rh":41.7,
 "ax_rms":0.0807,"ay_rms":0.0810,"az_rms":0.1043,"a_peak":0.3530,
 "vib_samples":323,"power_samples":81}
```

### Fields

| Field | Unit | Sensor | How it is made |
|---|---|---|---|
| `uptime_ms` | ms | ESP32 | Time since the ESP32 started. The ESP32 has no real clock |
| `duty` | % | ESP32 | The fan speed setting (PWM at 25 kHz) |
| `rpm` | rev/min | Fan tach wire | Hardware pulse counter, 2 pulses per turn, scaled to the real elapsed time. A glitch filter ignores spikes shorter than 10 µs |
| `current_ma` | mA | INA219 | Mean of about 100 samples per second |
| `bus_v` | V | INA219 | Mean of the same samples |
| `hub_c` | °C | TMP117 | Temperature at the fan hub |
| `airflow_c` | °C | AHT20 | Air temperature in the airflow. The sensor sits in the airflow on purpose, as an airflow proxy |
| `rh` | % | AHT20 | Relative humidity |
| `ax_rms`, `ay_rms`, `az_rms` | m/s² | ADXL345 | Vibration on each axis: RMS of about 400 samples per second, **with the steady part (gravity) removed first**, so only the shaking is left |
| `a_peak` | m/s² | ADXL345 | Largest swing on any axis in that second, centre to edge (half of max − min) |
| `vib_samples` | count | ADXL345 | How many vibration samples went into this second (target 400) |
| `power_samples` | count | INA219 | How many current samples went into this second (target 100) |

The X axis of the accelerometer is the front–back (airflow) axis.

### Known issues with the messages

These are planned for the firmware session, before real data is recorded:

1. **Lost sampling time.** About 19% of each second is lost: `vib_samples` is about 323 of 400 and `power_samples` about 81 of 100. One known cause is the blocking AHT20 read (about 80 ms). The rest will be measured.
2. **`nan` breaks the message.** If a sensor read fails, the value can be `nan`, which is not valid JSON. The whole message is then rejected, and the good readings are lost with it. Fix: send `null` for a failed read.
3. **Silent truncation.** The message is built in a fixed 400-character buffer. A longer message would be cut off without an error, which gives invalid JSON. Fix: check the length when the message is built.

---

## 3. Database schema

### Tables

```mermaid
erDiagram
    sites ||--o{ systems : contains
    systems ||--o{ equipment : contains
    equipment ||--o{ readings : produces
    sites {
        int site_id PK
        text name
    }
    systems {
        int system_id PK
        int site_id FK
        text name
        text type
    }
    equipment {
        int equipment_id PK
        int system_id FK
        text mqtt_id
        text name
        text model
    }
    readings {
        timestamptz time PK
        int equipment_id PK
        jsonb payload
    }
    rejected_messages {
        bigint id PK
        timestamptz received_at
        text topic
        text raw
        bytea raw_bytes
        text error_type
    }
```

(`readings` also has one typed column per reading field. They are left out of the diagram to keep it readable.)

### The hierarchy: sites → systems → equipment

Each reading belongs to a piece of equipment, which belongs to a system, which belongs to a site. Today this is one site (`home-lab`), one system (`rig-1`) and one fan (`fan1`, an Arctic P12 Pro).

**Why a hierarchy for one fan:** it is a small subset of two public building-data standards, **Project Haystack** and **Brick Schema**. The same structure works for a fleet of fans in phase S1, and later for a building (systems → equipment → points). A flat table with a fan name would break as soon as there is more than one site or system.

`equipment.mqtt_id` links a row to its MQTT topic: `rig/<mqtt_id>/features`.

**Integer IDs:** small, fast to join and easy to read while debugging. All records are created in one place, so IDs cannot clash.

### `readings`

One row per fan per second.

- **Typed columns**, one per field in section 2 (`SMALLINT`, `INTEGER`, `BIGINT` or `REAL`). These are fast to filter and average in SQL.
- **`payload` (`JSONB`, `NOT NULL`):** the full message as received and parsed. It is the ground truth: it keeps fields that have no column yet, and it lets me check every column against the original. A NULL payload could only come from a bug in my code, so the database refuses it.
- **`time`:** set by the ingest service when the message arrives, in UTC. The ESP32 has no real clock. UTC never jumps, unlike UK local time.
- **Primary key `(equipment_id, time)`:** one reading per fan per moment, and fast queries for one fan over a time range.

**Hypertable.** `readings` is a TimescaleDB **hypertable**, split into 1-day **chunks**. Each chunk is a hidden table holding one day of data. Queries on recent data only touch recent chunks, so they stay fast as the table grows. I always query `readings`; TimescaleDB sends each query to the right chunks. Later: compression for old chunks, a retention policy, and continuous aggregates (pre-computed averages).

### `rejected_messages`

The **dead-letter table**: every message the ingest service could not store, kept as data.

| Column | Why |
|---|---|
| `id` | Unique number, generated by the database. There is no natural key: two rejects can arrive at the same moment |
| `received_at` | When it arrived (UTC, filled by the database) |
| `topic` | Where it came from |
| `raw` | The message as readable text. Bytes that are not valid text are written as escapes, e.g. `\xff` |
| `raw_bytes` | The **exact** bytes received (`BYTEA`). The text version alone cannot tell the single byte `0xff` from the four characters `\xff` |
| `error_type` | The kind of failure, e.g. `JSONDecodeError`, so rejects can be counted by type |
| `error_message` | The detail, for a human |

**Why keep rejects as data, not only log lines:** a reject is a signal. A run of rejects can mean a failed sensor, a truncated message, a bug in the fleet simulator or a firmware change. In a table, I can count them, chart them and show them in the event feed. It is a plain table, not a hypertable, because rejects should be rare.

### How the schema is applied

The database starts empty: `docker compose up -d` does not create any tables. I then run `python db/migrate.py` by hand. It runs the numbered SQL files in `db/migrations/` that have not run yet, in order, and logs each one in the `schema_migrations` table. `001_schema.sql` creates the tables and the rig's site, system and equipment rows. `002_add_sim1.sql` adds the first simulated fan. The same command updates an existing database: it runs only the new files. To change the schema, I add a new numbered file and never edit one that has already run.

---

## 4. Ingest service

`ingest/ingest.py` is one Python file. It takes each message from the broker, checks it, and stores it as one row in `readings`, or as one row in `rejected_messages` if it is bad. It must keep running when the broker or the database is down.

### How it runs

```mermaid
flowchart TD
    A[Load .env, set up logging] --> B{connect_db}
    B -- ok --> C[conn open]
    B -- fails --> D[Outage state<br/>conn = None]
    C --> E[MQTT loop<br/>broker retried 1 to 30 s]
    D --> E
    E --> F[on_connect<br/>subscribe rig/+/features]
    F --> G[on_message<br/>once per reading]
    E -. broker lost .-> H[on_disconnect / on_connect_fail<br/>log, paho retries]
    G --> Z[Ctrl+C<br/>finally: disconnect, close]
```

1. **Settings.** The repo-root `.env` is loaded by its full path, so a `.env` elsewhere is never used by mistake. If it is missing, the service stops with a clear message. Required settings (database name, user, password) use `os.environ[...]`, so a missing one fails at once. Optional ones (hosts, ports) use `os.getenv(..., default)` and point at the local Docker containers. The password is never logged, only whether it is set.
2. **Database.** `connect_db()` opens one connection and keeps it open. `autocommit=True` saves each INSERT at once, so one failed insert never blocks the next. `connect_timeout=3` stops a reconnect attempt from waiting long while the database is down. If the database is down at startup, the service starts in the outage state (below) instead of crashing.
3. **Broker.** `connect_async()` and `loop_forever(retry_first_connection=True)` mean a broker that is down at startup is retried, not fatal. `reconnect_delay_set(min_delay=1, max_delay=30)` makes paho wait longer after each failed attempt, up to 30 s.
4. **Subscribe in `on_connect`.** paho calls `on_connect` each time the broker accepts the connection, so the subscription to `rig/+/features` is renewed after every reconnect. `+` matches any fan id.
5. **Stop.** Ctrl+C ends the loop. The `finally` block disconnects from the broker and closes the database connection, if there is one.

### From message to row

```mermaid
flowchart TD
    M[on_message] --> Q{Database down?}
    Q -- yes --> O[Outage branch<br/>count lost, retry every 5 s]
    O -- back --> P
    O -- still down --> X[Message dropped]
    Q -- no --> P[Parse JSON<br/>must be an object]
    P --> K[Known equipment?]
    K --> I[INSERT into readings<br/>ts = arrival time]
    I --> S[Stored]
    P -. bad .-> R[reject: rejected_messages]
    K -. unknown .-> R
    I -. DataError .-> R
    I -- OperationalError --> OS[Enter outage state]
```

- **Topic → equipment.** The topic is `rig/<mqtt_id>/features`. `get_equipment_id()` looks up the `equipment_id` once and caches it in `equipment_ids`. Unknown ids are not cached, so a fan added to the table later is found on its next message. The risk: if a fan's id changes in the table, the cache is stale until the service restarts.
- **The mapping dict.** `COLUMNS` maps each payload key to its `readings` column. Today every name is the same, but the firmware and the schema can now rename fields separately. `READING_COLS` is built from it, and `build_insert()` builds the INSERT from the column list, so a new reading field is a one-line change.
- **Placeholders.** Values are always passed as `%s` parameters, never put into the SQL text, so a message can never change the SQL (SQL injection). Table and column names cannot be parameters, so they come only from this file. The value list must match the column list one for one, in the same order (build log 17).
- **The timestamp** is `datetime.now(UTC)`, taken on the first line of `on_message` and passed into `handle_message`. So it is the arrival time, before any reconnect or database query. The ESP32 has no real clock.
- **Missing keys** are stored as NULL and logged as a WARNING, so a firmware change is noticed.
- **The payload** is stored in full as `JSONB`, so fields without a column are not lost.

### Validate at the boundary

The ingest service is where outside data enters the system, so it checks every message once, here:

| Check | Fails as | Example |
|---|---|---|
| Valid text and JSON | `UnicodeDecodeError`, `JSONDecodeError` | the byte `0xff`; `{"duty": ` |
| A JSON object | `NotAnObject` | `42`, `[1, 2]` |
| Known equipment | `UnknownEquipment` | topic `rig/fan99/features` |
| Values the database accepts | `DataError` (e.g. `NumericValueOutOfRange`) | `{"duty": 99999}` |

Each failure goes through one `reject()` helper. It stores the topic, the text (bad bytes written as escapes with `backslashreplace`), the exact bytes, the error type and the error message, and logs a WARNING. `scripts/send_bad_messages.sh` sends one example of each.

**Which errors are caught:**

| Error | Meaning | What happens |
|---|---|---|
| `DataError` | A bad value in the message | Rejected |
| `OperationalError` | A database problem (down, restarted) | Outage state |
| `ProgrammingError` | A bug in my code | Not caught: the service stops loudly |

`handle_message` only answers "is this message good?". `on_message` wraps it and handles database outages. One function per job.

### Outages

**Database down.** On `OperationalError`, `on_message` records the time (`time.monotonic()`, which never jumps, unlike the wall clock) and enters the outage state. Each message after that is dropped and counted. At most every 5 s, one message triggers a reconnect attempt. When it works, the service logs `database back after 19 s, 18 messages lost`, and that message is stored normally. The service never waits inside `on_message`. If it waited, messages would queue up and get the wrong arrival time when the database came back. A gap in `readings` is honest; a backlog with wrong times is not. The same rule applies at startup. Lost messages are not recovered until Kafka, in phase 2.

**Broker down.** paho logs the disconnect (`on_disconnect`: WARNING if it was a failure, INFO for a normal disconnect) and reconnects by itself, with a growing delay. Readings sent while the broker is down never arrive. The ESP32 only publishes while it is connected.

### Logging

The `logging` module replaced `print`. Each line has a time and a level. The level is set by `LOG_LEVEL` in `.env` (default `INFO`).

| Level | Used for |
|---|---|
| DEBUG | Every stored reading |
| INFO | Startup, connected, database back, stopping |
| WARNING | Rejects, missing keys, broker lost |
| ERROR | Database down |

Values are passed as arguments (`log.info("database: %s", db_name)`), not formatted into the text first, so `logging` only builds the text if the line is shown.

### How to run it

With `.env` filled in, start the stack, apply the migrations, then start the service:

```
docker compose up -d
python db/migrate.py
python3 ingest/ingest.py
```

Normal output:

```
INFO    database: fanrig, user: rig, mqtt host: localhost
INFO    password set: True
INFO    database connected
INFO    MQTT connected: Success
```

Add `LOG_LEVEL=DEBUG` to `.env` to see every stored reading. Stop with Ctrl+C.

### How to test it

Install the test tools once, then run the checks from the repo root:

```
pip install -r ingest/requirements-dev.txt
ruff check .
ruff format --check .
pytest
```

`ruff check` finds likely bugs without running the code. `ruff format --check` checks the layout. `pytest` runs the code.

These are **unit tests**: they need no database, broker or `.env`. All startup code is in `main()`, so importing `ingest.py` connects to nothing. The tests replace the database connection with a fake that records each call, and freeze the clock to test outages without waiting.

| Area | What is tested |
|---|---|
| `build_insert` | One placeholder per column |
| `handle_message` | Good messages are stored; bad messages and unknown fans are rejected; missing keys are stored with a warning; the equipment cache skips the query |
| `on_message` | All five outage paths: database up, outage starts, too soon to retry, retry fails, retry works |

They do not run real SQL, so they cannot catch a mismatch with the schema. The integration tests cover that.

#### Integration tests

These run the real SQL against a real TimescaleDB. They need the database container running and a filled-in `.env`:

```
docker compose up -d
pytest -m integration
```

The tests never touch the `fanrig` database. At the start of a run, a session fixture (`test_db` in `ingest/tests/conftest.py`) creates a separate database, `fanrig_test`, by running the real migrations. Before each test, the `clean_db` fixture empties `readings` and `rejected_messages`, resets the equipment cache, and points `ingest.conn` at `fanrig_test`. At the end of the run, `fanrig_test` is dropped. Without `.env` or a reachable database, the tests are skipped, not failed.

| Test | What it proves |
|---|---|
| Good message | Stored in `readings`, in the right columns, with the payload as JSONB |
| Value too big for its column | Rejected as `NumericValueOutOfRange`; nothing stored in `readings` |
| Unknown equipment | Rejected as `UnknownEquipment`; the id is not cached |
| Invalid bytes | Rejected as `UnicodeDecodeError`; `raw_bytes` keeps the exact bytes |
| Simulated fan | `sim1` is added, in the same system as the real fan |
| Second migration run | Changes nothing in the log |

The integration tests are marked `integration`, so you can choose what to run:

| Command | Runs |
|---|---|
| `pytest` | Everything |
| `pytest -m "not integration"` | Unit tests only: fast, no database needed |
| `pytest -m integration` | Integration tests only |

## 5. Results

All results come from **one baseline run** on one fan. They describe this rig on this day, not fans in general.

### How the baseline was recorded

- **When:** 22 Dec 2026, 10:25:25 to 19:10:26 (UTC), with `scripts/sweep.sh`.
- **Steps:** a 0% start hold, then up to 100% and back down to 0%, twice, in steps of 20% duty, 25 minutes per step: 21 steps, 8 h 45 min. The turning points (0% and 100%) are held once, not twice. The script logs a timestamp at each step.
- **Conditions:** the rig sat on the table, taped in place, and was not touched during the run. The hub sensor was taped with Kapton strips. Nothing else ran in the room. The house heating came on at 11:47 (the radiator about 1 m from the rig was switched off), so the room warmed slowly during the run.
- **Check:** query `08` found 21 steps, each lasting 24:58–24:59, so every step held its full 25 minutes. Before the clean-up, the last 0% step ran on for 21 minutes after the script ended, until the ESP32 was switched off. Those extra rows were deleted.

### Cleaning the table

Earlier data was removed in two stages, after counting first and inside a transaction each time:

```sql
-- 20 Dec: test data recorded with a loose sensor and an unfixed rig
-- (backed up first: pg_dump, and \copy (SELECT * FROM readings ORDER BY time) to CSV)
BEGIN;
DELETE FROM readings WHERE time < '2026-12-17 13:00';
TRUNCATE rejected_messages RESTART IDENTITY;
-- check the counts, then:
COMMIT;

-- 27 Dec: everything outside the 22 Dec run (36,873 rows deleted, 31,476 kept)
BEGIN;
DELETE FROM readings
WHERE time < '2026-12-22 10:25:25'
   OR time > '2026-12-22 19:10:26';
-- check the count, then:
COMMIT;
```

### Evidence that the pipeline works

- **31,476 rows** in 8 h 45 min, against about 31,500 expected at one reading a second (99.9%).
- **5 gaps** over 1.5 s (query `05`), the longest 3.9 s, about 13 s in total. They do not line up with duty changes, so short Wi-Fi drops are the likely cause. A gap shows *that* data is missing, not *why*.
- **0 rejected messages** in the whole run (query `02`).
- **0 mismatches** between the typed columns and `payload` (query `06`).
- Normal spacing between readings is 1.00–1.20 s, so the 1.5 s gap threshold ignores timing wobble but catches one missed message. In an earlier test, an 11.9 s gap in `readings` matched the log line "database back after 11 s, 11 messages lost".
- RPM moves in steps of 30. The fan sends 2 pulses per turn and the ESP32 counts them for about 1 s, so one pulse more or less changes the reading by 30 RPM. The fan's speed does not change.

### A normal second at each duty level

Averages over every step at that level (queries `04` and `07`):

| Duty | RPM | Current (mA) | Vibration (`ax_rms`) |
|---|---|---|---|
| 0% | 0 | 6.2 | 0.077 |
| 20% | 883 | 21.3 | 0.13 |
| 40% | 1423 | 45.8 | 0.22 |
| 60% | 1961 | 81.8 | 0.30 |
| 80% | 2490 | 135.5 | 0.42 |
| 100% | 3035 | 215.6 | 1.02 |

- 0% is the noise floor: 6.2 mA standby current, vibration about 0.077.
- Vibration rises steadily up to 80%, then more than doubles from 80% to 100%, while RPM rises only 22%. This held on the fixed mount, so it is a property of the rig, most likely a resonance near 3000 RPM, not the loose sensor.
- Current overshoots for about a minute at each step up, then settles (for example, about 223 mA to 215 mA at 100%).

### Up vs down (query `07`)

- RPM and current are the same in both directions at every level.
- Vibration is the same at 20% and 40%, almost the same at 60% (0.304 down, 0.296 up), and higher going down at 80% (0.445 down, 0.401 up).
- The 80% difference does not look like a direction effect. The four 80% steps read about 0.39, 0.41, 0.41 and 0.48, in time order: vibration crept up over the day, and the last one came after a sudden change at 16:51 (below).
- On 17 and 20 Dec, one sweep each way on different days showed a much bigger difference (0.338 vs 0.206 at 80%). On a fixed mount it mostly disappears, so that difference came from the mounting and the day, not the direction.

### Changes during the run

- **16:51:** in the middle of the second 100% step, vibration dropped suddenly from about 1.05 to 0.94 and stayed there, with RPM and current unchanged. A sudden change with no change in speed points to something mechanical, such as the rig or sensor shifting slightly. The next 80% step read about 0.48, against about 0.41 before.
- **Slow drift:** vibration at the same duty rose a little over the day. The room warmed from 11:47, which may explain it. The temperature columns are not analysed yet.

### Earlier data, checked on the baseline

From the test runs (to 17 Dec) and the 17/20 Dec sweeps, recorded with a loose sensor or on a different mount:

| Earlier observation | On the baseline |
|---|---|
| 40% vibrated more than 60% (17/20 Dec sweeps) | Gone: vibration rises steadily. It came from the mounting. |
| Vibration more than doubles at 100% | Still there, and larger on the table (about 1.02, against about 0.7 before). A property of the rig. |
| Current overshoots at each step up | Still there. |
| 2–4 s stalls at duty changes | Gone: each new step starts about 1 s after the last ends. |
| Standby 6.2 mA, noise floor about 0.075 | Confirmed. |

## 6. Limitations and next steps (outline)

To write at the end of the phase.

- One fan; test data only so far.
- The sampling loss and the `nan` issue, until the firmware session.
- Ingest time, not device time; lost messages during a database outage are counted, not recovered.
- No broker password yet.
- Migrations are run by hand, until the stack moves to Kubernetes.
- The rig sends all 14 readings every second. Real field devices (for example, battery-powered LoRaWAN sensors) often split readings across messages, or send a value only when it changes. There, a missing field may only mean that its message has not arrived. A real fleet would need to track how old each field is.
- Next: Kafka (phase 2), so every model reads the same live stream.

---

## Milestones

| Date | Milestone |
|---|---|
| 6 Nov 2026 | Docker installed; Mosquitto broker running |
| 6 Nov 2026 | MQTT tested in the container, from the Mac and over Wi-Fi |
| 6 Nov 2026 | ESP32 publishing all readings once a second; duty commands over MQTT |
| 9 Nov 2026 | Docker Compose: broker and TimescaleDB together; schema created |
| 9 Nov 2026 | Ingest service storing rows; then all 14 readings plus the raw payload |
| 11 Nov 2026 | Ingest service survives bad messages |
| 12 Nov 2026 | Dead-letter table with exact raw bytes; `payload NOT NULL` |
| 12 Nov 2026 | Ingest service survives database outages: drop, count, reconnect |
| 13 Nov 2026 | Logging; broker retried at startup; clean stop on Ctrl+C |
| 13 Nov 2026 | Code review of `ingest.py`; database down at startup handled |
| 7 Dec 2026 | Unit tests for the ingest service: messages and all five outage paths |
| 17 Dec 2026 | Integration tests for the ingest service against a throwaway TimescaleDB |
| 17 Dec 2026 | SQL queries on the data: averages, gaps, rejects and a column-vs-payload check |
| 29 Dec 2026 | Database migrations with a small runner; first simulated fan (`sim1`) added |