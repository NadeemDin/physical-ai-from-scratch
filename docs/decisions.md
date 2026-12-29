# Decisions

Each entry records what I chose, why, and what else I considered.

---

## The LLM explains, it never acts (4 Nov 2026)
**Decision:** the LLM only writes explanations. The safety cut-off is hard-coded on the ESP32.
**Why:** safety must be deterministic and work without the network. An LLM can be wrong or slow.
**Alternatives:** let the LLM trigger actions. Not acceptable for a safety function.

## Security basics (6 Nov 2026)
**Decision:** the database port is bound to `127.0.0.1` only. Secrets live in ignored `.env` and `secrets.h` files, with committed example files. All SQL is parameterised.
**Why:** the database is never reachable from the network. Secrets never reach GitHub. Parameterised SQL prevents SQL injection.
**Alternatives:** an open database port (simpler, unsafe). The MQTT broker is open to the Wi-Fi for now, because the ESP32 needs it. A broker password comes later.

## Health states (8 Nov 2026, updated 11 Nov 2026)
**Decision:** Normal, Watch, Fault and Unknown. Resonance is a watch state, not a fault. The health state is worked out from connectivity, operating state and condition. When connectivity is not online, health is Unknown.
**Why:** passing through resonance is normal, staying in it needs attention, and a shift in resonance can be an early sign of a loose mount. With no data, I cannot claim the fan is healthy, so the UI must never show Normal for a fan that is offline.
**Alternatives:** a single healthy/faulty flag. Too coarse to show early warnings, and it has no honest answer when data stops.

## Equipment hierarchy based on Haystack and Brick (9 Nov 2026)
**Decision:** I store equipment as sites → systems → equipment, with readings linked to equipment.
**Why:** this matches how real buildings and plants are organised. It is a small subset of Project Haystack and Brick Schema, so the model can grow from one fan to a fleet or a building without a redesign.
**Alternatives:** one flat readings table with a fan name column. Simpler, but it breaks as soon as there is more than one site or system.

## Integer IDs (9 Nov 2026)
**Decision:** I use integer IDs for sites, systems and equipment.
**Why:** they are small, fast to join and easy to read while debugging. All records are created in one place, so there is no risk of two IDs clashing.
**Alternatives:** UUIDv7. Better when IDs are public or many sites create records independently. I will switch only if that becomes true.

## Readings as a TimescaleDB hypertable (9 Nov 2026)
**Decision:** `readings` is a hypertable with 1-day chunks and the key `(equipment_id, time)`.
**Why:** a hypertable splits data into time chunks, so recent-data queries stay fast as the table grows. The key allows one reading per fan per moment and supports queries per fan over time.
**Alternatives:** a plain Postgres table. Works at first, but gets slower and is harder to compress or expire later.

## Ingest time as the timestamp (9 Nov 2026, updated 13 Nov 2026)
**Decision:** `time` is set by the ingest service when the message arrives, in UTC. It is taken on the first line of `on_message` and passed into `handle_message`, before any reconnect attempt or database query.
**Why:** the ESP32 has no real clock, only `uptime_ms` since boot. UTC never jumps, unlike UK local time, which changes twice a year.
**Alternatives:** add a real-time clock or NTP time sync to the ESP32. More accurate, but extra work for under a second of difference. `uptime_ms` is still stored, so I can check timing later.
**Update (13 Nov):** found in the code review. `ts` was taken inside `handle_message`, after the outage reconnect and the first `get_equipment_id()` query, so it could be a little late. Only milliseconds today, but the rule is: record the arrival time at the entry point. Kafka will need the same.

## Raw payload kept as JSONB (9 Nov 2026)
**Decision:** every row stores the full MQTT message in a `payload` JSONB column, as well as the typed columns.
**Why:** the payload is the ground truth. It keeps fields that have no column yet, and it lets me check that each column holds the right value.
**Alternatives:** columns only. Smaller, but a firmware change or an ingest bug would lose data with no way to recover it.

## Payload-to-column mapping dict (9 Nov 2026)
**Decision:** the ingest service uses a dict that maps each payload key to a readings column. The INSERT is built from it.
**Why:** the firmware and the database can rename fields independently. Adding a column is a one-line change, and the column names and values always stay in the same order.
**Alternatives:** a plain list (works today, because all names match) or a hand-written INSERT (easy to get the order or count wrong).

## AHT20 in the airflow, read every second (9 Nov 2026)
**Decision:** the AHT20 sits in the airflow as an airflow proxy (`airflow_c`). It stays at one reading per second. The read will change from blocking to non-blocking.
**Status:** planned, not built. The current firmware still uses a blocking read. The change is scheduled after phase 1, before the resonance sweep.
**Why:** small airflow changes are useful in the charts and as model input. The current read method also costs sampling time, which a non-blocking read fixes.

**Blocking vs non-blocking:** the ESP32 does one task at a time, in a fast loop. Each second it must take 400 vibration samples (one every 2.5 ms), 100 current samples (one every 10 ms), one AHT20 reading, and send the message.
- **Blocking read (current code):** the ESP32 tells the AHT20 to measure, then waits about 80 ms for the result and does nothing else. Every vibration and current sample due in that time is skipped.
- **Non-blocking read (planned):** the ESP32 tells the AHT20 to measure, then goes straight back to sampling. About 80 ms later, when the result is ready, it collects it. No samples are skipped for the AHT20.

**The numbers:** today, about 19% of each second is lost (vibration samples about 323 of 400, power samples about 81 of 100). That is about 190 ms. The AHT20 wait explains about 80 ms of it. I will measure the rest in the firmware session (possible causes: the sensor library waiting longer than 80 ms, sending the MQTT message, reading the other sensors).

**Alternatives:** read the AHT20 every 5 seconds. Simpler, and the gap happens only once in 5 seconds, but it loses the 1-second airflow detail.

## Data collection order (9 Nov 2026)
**Decision:** finish phase 1 → AHT20 fix → tape the rig in place → resonance sweep → healthy baseline → staged faults.
**Why:** each step depends on the one before. The healthy baseline must exist before any fault, so every fault can be compared with normal. Faults are staged safely, for example Blu-Tack added with the fan stopped.
**Alternatives:** start recording faults straight away. Faster, but with no baseline and with flawed sample counts.

## Bad data handling (11 Nov 2026)
**Decision:** `payload` is `NOT NULL`. Messages that cannot be stored (bad JSON, wrong types) go to a `rejected_messages` table with the time, topic, raw text and error.
**Why:** a NULL payload can only come from a bug in my code, so it should fail loudly. Transmission faults are a real signal, so I keep them as data I can count and chart, not just log lines.
**Alternatives:** allow NULL payloads (hides bugs) or only log bad messages (the signal is lost when the logs rotate).

## Labelling in two layers, all in the UI (11 Nov 2026)
**Decision:** all labels are made in the UI. I record the rig condition (for example "1 g Blu-Tack on blade 3") separately from the data labels, which I select from charts or clusters.
**Why:** the project should prove its own labelling workflow. The rig condition gives independent ground truth for testing, so the evaluation is not circular.
**Alternatives:** labels from an experiment log by start and end time. Simple, but it skips the UI workflow and ignores what the data shows.

## Operating state and condition are separate axes (11 Nov 2026)
**Decision:** every moment has an operating state and a condition. Operating states: unpowered, stopped, starting, spinning up, running, speed change, coasting down. Conditions: normal, imbalance, blocked intake, blocked exhaust, loose mount, speed drift, power loss, and more as I find them.
**Why:** a fault does not disappear during a transient. Imbalance force grows with speed squared, so a spin-up shows it across every speed (run-up / coast-down analysis). Models compare like with like: imbalance during spin-up against normal spin-up, never against steady running. The operating state is mostly worked out from duty, RPM, current and voltage; I only confirm it. I label the condition.
**Alternatives:** one label per moment, with transients kept apart from faults. Simpler, but it throws away the spin-up and coast-down signal and mixes "what the fan is doing" with "what is wrong".
**Note:** labels record what is true. "Potential" or "suspected" is a model's confidence, and belongs in the model outputs, not in labels.

## Connectivity status: online, stale, offline (11 Nov 2026)
**Decision:** each device has a connectivity status. Online: messages arrive. Stale: no message for a few seconds (a timeout in the service). Offline: the MQTT last will says `offline`.
**Why:** connectivity is about the data, not the machine. Stale is needed because the last will can take about 20 seconds (keepalive timeout), and it is never sent if the broker itself stops.
**Alternatives:** rely on the last will only. It misses broker failures and leaves a gap of about 20 seconds where a lost fan still looks healthy.
**Note:** an unpowered fan with a powered ESP32 is still online. It shows as the operating state "unpowered" (about 0 V and 0 mA), not as offline.

## Failed sensor reads are sent as null (11 Nov 2026)
**Decision:** when any sensor read fails, the firmware sends `null` for that field, never `nan`. The ingest service stores it as a NULL in that column and stores the other fields normally.
**Status:** planned, not built. Part of the firmware session.
**Why:** `nan` is not valid JSON, so one failed sensor makes the whole message unreadable, and the good values are lost with it. `null` is valid JSON and means "no value", so only the failed field is missing.
**Alternatives:** keep `nan` and let the dead-letter table catch it (loses all the good fields), or parse `nan` in Python (Postgres JSONB rejects it anyway).

## A fan unit is the fan plus its instruments (11 Nov 2026)
**Decision:** I monitor each fan as one **unit**: the fan itself, plus the instruments that measure it (the ESP32 and its sensors). Any problem in the unit is a fault of that unit, including a failed sensor.

**In the data:** the fan and its instruments are stored as separate equipment under the same system. This tells me *which part* failed: the fan (a **machine fault**, such as imbalance) or a sensor (an **instrument fault**, such as no airflow reading). This matches how Haystack and Brick model a device and the points it measures.

**In the UI:**
- **Fleet view:** each fan unit has one patch. A machine fault or an instrument fault turns that patch to Fault (coral). Worst child wins.
- **Fan view** (click a fan): one geodesic for the whole unit. There is no geodesic per sensor.
- Each fault type has its own **shape** and **callout**, so I can tell them apart at a glance:

| Fault | Colour | Shape | Callout |
|---|---|---|---|
| Imbalance (machine) | coral | spike | `FAN01 · IMBALANCE` |
| Sensor failed (instrument) | coral | affected patch goes dark or hollow, like a missing piece | `FAN01 · SENSOR: AHT20` |

**Why:**
- A NULL from a sensor that should always report means I have lost part of my monitoring. That is a failure and needs action, so it shows at Fault level.
- The action is different, though. For a machine fault, I stop or repair the fan. For an instrument fault, I fix the sensor or wiring. The separate shape and callout stop a loose wire from looking like imbalance.

**Effect on the models:** when a sensor fails, the checks that need it cannot be judged. For example, with no airflow reading, "blocked intake" is unknown. Checks that do not need that sensor carry on.

**Alternatives:**
- One item in the data as well as the UI. Simpler, but I would lose which part failed.
- A geodesic per sensor. Too much detail for the fan view.
- Instrument faults as Watch (amber). Rejected: losing a sensor means losing monitoring.

## Data quality is its own status (11 Nov 2026)
**Decision:** each device has a data quality status (ok, or instrument fault naming the sensor), separate from connectivity, operating state and condition.
**Why:** data can arrive (online) and still be untrustworthy. Connectivity asks "is data arriving?"; data quality asks "can I trust it?".
**Alternatives:** fold it into connectivity. Simpler, but "online with a dead sensor" would have no honest way to show.

## Database outages: drop and count, never block (12 Nov 2026)
**Decision:** when the database is down, the ingest service drops each message, counts it, and tries to reconnect at most every 5 seconds. It never waits inside `on_message`. When the database is back, it logs how long the outage was and how many messages were lost. The same reconnect logic is used at startup.
**Why:** `time` is ingest time, so it is only correct if each message is stored when it arrives. Waiting inside `on_message` makes messages queue up, and the backlog would get the wrong timestamps when the database returns. A visible gap in `readings` is honest; a backlog with wrong times looks normal but is wrong.
**Alternatives:** block and retry until the database is back (wrong timestamps), or buffer messages in memory with their arrival time (more complex, and lost anyway if the service stops). Lost messages cannot go to `rejected_messages`, because it is in the same database.

## No local spool for outages; Kafka will replay instead (12 Nov 2026)
**Decision:** I do not build a local "store and forward" spool for messages that arrive while the database is down. Until phase 2, those messages stay dropped and counted. Kafka, in phase 2, keeps every message on disk, so the database writer can catch up after an outage with the original timestamps.
**Why:** a spool (record the arrival time, append the message to a file, replay it with `ON CONFLICT DO NOTHING` when the database is back) is a small version of what Kafka does. I understand how it would work, and Kafka is the skill I want to learn, so I spend the time there.
**Note:** the timestamp problem was never the ESP32's missing clock. `time` is the arrival time at the ingest service. It is only wrong if processing is delayed and the time is taken late. Any buffer must record the arrival time when the message arrives.
**Alternatives:** build the spool now (one session; useful practice, but it duplicates phase 2).

## Validate at the boundary (13 Nov 2026)
**Decision:** the ingest service checks every message before it touches `readings`, in this order: valid bytes and JSON → a JSON object → known equipment → values the database accepts. A message that fails any check goes to `rejected_messages` through one `reject()` helper. `handle_message` only answers "is this message good?"; database outages are handled one level up, in `on_message`.
**Why:** the ingest service is where data from outside (the ESP32, later the fleet simulator) enters my system. If bad data gets past this point, every query, dashboard and model downstream has to defend against it. Checking once, at the entry point, keeps everything after it simple. Keeping message checks and outage handling in separate functions means each one has one job, and a bad message can never be confused with a database problem.
**Alternatives:** let the database reject bad rows and catch whatever fails (types would be checked, but not "is this a known fan" or "is this an object"), or clean the data later in SQL (bad rows would already be mixed in with good ones).

## Start in the outage state if the database is down at startup (13 Nov 2026)
**Decision:** if the first `connect_db()` fails, the service logs an error, sets `conn = None` and starts in the outage state. It still connects to the broker. `on_message` then drops, counts and reconnects exactly as in any other outage.
**Why:** found in the code review. Before this, a database that was down at startup crashed the service, with no retry. The broker was already retried at startup, so the two outages behaved differently. Now there is one rule for both: the service never stops because something it depends on is down. Tested: database stopped, service started, database started 19 s later → "database back after 19 s, 18 messages lost", and rows were stored again.
**Alternatives:** retry the database in a loop before connecting to the broker (simple, but the service looks dead and nothing is counted), or let it crash and rely on Docker to restart it (works later in Compose, but hides the outage and loses the count).

## Startup code lives in main() (16 Nov 2026)
**Decision:** all the startup code in `ingest.py` (settings, logging, database, broker) is in `main()`. It runs only when the file is run directly. Importing the file only defines things.
**Why:** it lets me import and test the functions without starting the service or touching the real database. Python runs a whole file when it is imported, so with startup code at the top level, `import ingest` would connect to the database and then wait in the MQTT loop forever. The tests would never start.
**Alternatives:** move the functions into a separate file from the startup code. Also works, but the service is still small enough for one file.

## Ruff and pytest, each for a different job (16 Nov 2026)
**Decision:** I use `ruff check`, `ruff format` and `pytest`. Their settings are in one `pyproject.toml` at the repo root, with the ruff rules listed explicitly.
**Why:** ruff checks my code for potential bugs without running it, and keeps the formatting standard. Pytest runs the code and checks that it does the right thing, but only the lines my tests reach. Listing the rules means that a new ruff version cannot change which checks I run.
**Alternatives:** pytest alone (misses problems in code that no test runs), or separate tools such as flake8, black and isort (more to install and configure).

## Type checking in the editor (17 Nov 2026)
**Decision:** I use Pylance (pyright) in `standard` mode, as well as ruff and pytest. Two known warnings stay visible for now: `conn` can be `None`, and the built SQL is a plain `str`.
**Why:** it finds wrong types without running the code. Neither warning is a live bug: `on_message` guards `conn`, and only trusted names go into the SQL text. I would rather see them until I fix them properly than hide them.
**Alternatives:** silence them with `# type: ignore`. Quieter, but easy to forget.

## Terraform for all AWS resources (1 Dec 2026)
**Decision:** from phase 3, I define every AWS resource in Terraform, in an `infra/` folder. I create nothing by hand in the console.
**Why:** it is repeatable, so anyone can rebuild the same setup. I can create resources for a demo and destroy them afterwards, so nothing is left running and costing money. The files are versioned in git, so I can review each change and see how the setup changed over time. Because nothing is made by hand, the files are also a complete list of the resources I use and how each one is configured.
**Limit:** `terraform destroy` only removes what Terraform manages, so one resource made by hand breaks the rule. Budget alerts are the backup.
**Alternatives:** the AWS console. Faster for a first try, but hard to repeat, review or fully clean up.

## Unit tests use a fake database connection (7 Dec 2026)
**Decision:** the ingest unit tests replace the database connection with a small fake class that records every call. They test the Python side of the pipeline only.
**Why:** it lets me simulate how my code interacts with a database, without needing one. The tests are lightweight, fast and repeatable. The fake can also fail on demand, so I can test an outage without stopping a real database.
**Limit:** They cannot catch a schema mismatch, because that happens on the database side. Integration tests with a real TimescaleDB will cover that.
**Alternatives:** run every test against a real database. Closer to real use, but slower, it needs Docker running, and outages are hard to create on purpose.

## Integration tests use a separate throwaway database (17 Dec 2026)
**Decision:** the integration tests run against a real TimescaleDB database, `fanrig_test`, on the same Postgres server. At the start of a test run, a session fixture creates it from the real migrations (`db/migrations/`). Before each test, a second fixture empties `readings` and `rejected_messages`, resets the equipment cache and points `ingest.conn` at it. At the end of the run, the database is dropped.
**Why:** the unit tests cannot catch a schema mismatch because a fake connection accepts any SQL. These tests run the real SQL against the real schema, so a wrong column name, a wrong type or a value the database refuses makes a test fail. A separate database means the tests never touch my real `fanrig` data, and every run starts from the same clean state, so the results are repeatable. Using the real migrations means the test schema always matches the files in the repo.
**Limit:** they need Docker running. Without `.env` or a reachable database they are skipped, not failed. They are marked `integration`, so `pytest -m "not integration"` runs only the fast unit tests.
**Alternatives:** run the tests against the real `fanrig` database (no setup, but tests would mix with real readings, and cleaning the tables would delete real data). Or rely on the fake connection alone (fast, but blind to anything that happens on the database side).

## Remove the test data before recording a baseline (20 Dec 2026)
**Decision:** before I recorded a baseline, I deleted every reading from before 17 Dec 13:00 and emptied `rejected_messages`. I backed up both tables first (pg_dump and CSV). I kept a few stray 0% rows from 17 Dec 13:22, because they are real readings and the query time windows skip them.
**Why:** the old data was recorded with a loose hub sensor and a rig that was not fixed in place. Either one can cause vibration effects by itself, for example the jump at 100%. Mixed with the baseline, there would be no way to tell which rows to trust. The rejected messages all came from `send_bad_messages.sh`, not from the rig.
**Alternatives:** keep the old data and filter it out with time windows in every query. Possible, but every query would need the filter, and one forgotten filter would mix bad data into the results.

## Record the baseline in both directions (17 and 20 Dec 2026)
**Decision:** I recorded one sweep going down (17 Dec, 100 → 0%) and one going up (20 Dec, 0 → 100%), at 0, 20, 40, 60, 80 and 100% duty, about 30 minutes per step.
**Why:** if a reading is the same at a duty level whichever way the fan gets there, it depends on speed alone. If it differs, something else is involved, such as the order, the motor warming up, or settling time.
**Result:** RPM and current match in both directions (within 1 RPM and about 1 mA). Vibration (`ax_rms`) does not match from 40% up. The biggest difference is at 80%: 0.338 going down, 0.206 going up. Vibration also does not rise smoothly with speed: 40% is higher than 60% in both sweeps.
**Limit:** the two sweeps were on different days, with manual step changes of uneven length (20 to 54 minutes). So a difference can come from the direction or from the day: the rig position, the sensor tape or the room temperature. One sweep each way cannot separate these.
**Alternatives:** a single sweep in one direction. Faster, but it cannot show whether order matters at all.

## The baseline is one scripted, uninterrupted run (21 Dec 2026)
**Decision:** the baseline is one run of `scripts/sweep.sh`: a 0% start hold, then up, down, up, down (20 to 100%), 25 minutes per step, about 8 h 45 min in total. The rig sits on the table and is not touched during the run. The script logs a timestamp at every step. After the run, I delete all readings from before its start, so the table holds only this run.
**Why:** the 17 and 20 Dec sweeps showed a vibration difference, but different days could explain it. Several sweeps in both directions, in one run, on one day, in one position, remove that doubt. The script makes every step the same length, and the log records the exact step times, so I no longer have to find them afterwards with queries.
**Alternatives:** keep the manual sweeps (uneven step lengths, times found afterwards). Or use shorter steps, such as 10 minutes: RPM and current settle in 1 to 2 minutes, but vibration was still changing after 15 minutes, so short steps would miss the slow changes I want to study.

## No `runs` table: time windows now, `events` later (18 Dec 2026)
**Decision:** I do not add a `runs` table to label test runs. Queries use time windows for now. Labelled time ranges (schedules, maintenance, faults, tests) will go in the `events` table, as part of the labelling UI design.
**Why:** real equipment runs all the time or on a schedule. It has no "runs", so a `runs` table would only exist for my tests. A general `events` table covers tests and real-world events with one design.
**Alternatives:** a `runs` table now. Quick, but it is test scaffolding that the real system would not use.

## Database changes are migrations, run by my own small runner (28 Dec 2026)
**Decision:** every schema change is a numbered SQL file in `db/migrations/`. `python db/migrate.py` runs the files that have not run yet, in number order, and logs each one in a `schema_migrations` table. Each file and its log row are saved in one transaction, so a change is never half applied.
**Why:** Before this, the schema file only ran on an empty database, and every later change had to be applied by hand. Now every change is recorded in git and applied the same way each time. The same command works for a new database and an existing one. The integration tests build their database with the same runner, so they test the real migrations.
**Why not `db/init/`:** on an empty database, the container runs every file in that folder itself, but does not log it. The runner would then see `001` as missing, run it again, and fail because the tables already exist. So I removed that mount from `docker-compose.yml`, and only the runner creates tables.
**Limit:** I must run the command by hand after the database starts. I plan to automate it when the stack moves to Kubernetes, as a step that runs before each new version of the service starts. There is no automatic undo: to reverse a change, I write a new migration.
**Alternatives:** keep using only init files. They run only on an empty volume, so each change would mean deleting the data. Or use a ready-made tool such as dbmate or Flyway. They do more, but add another tool to install. My runner is about 60 lines and uses `psycopg`, which the project already has.