# Build log

Problems hit while building the rig (phase 0) and the data pipeline (phase 1): what happened, why and how it was fixed. If something in the [build guide](build.md) doesnt behave as described, look for the symptom here first.

## Phase 0 quick index

| # | Symptom | Step | Status |
| --- | --- |---|----|
| 1| Arduino error: "redefinition of `void setup()`" | 1| Fixed |
| 2 | Upload fails: "Unable to verify flash chip connection" |1 | Fixed |
| 3 | The official USB driver won't install | 1 | Not needed |
| 4 | Arduino Serial Monitor shows a few good lines, then garbage | 1 | Workaround |
| 5 | Output in Terminal forms a diagonal "staircase" | 1 | Fixed |
| 6 | Upload fails: "port is busy" | 1 | Routine |
| 7 | Upload fails: "No such file or directory" for the port | 1 | Fixed |
| 8 | "AHT20 not found", then nothing more | 2 | Fixed |
| 9 | Typing a speed sets the fan to 0% | 6 | Fixed |
| 10 | RPM counted with no 12V connected | 6 | Expected |
| 11 | RPM reads ~751,000 (correct only at 100%) | 6 | Fixed |
| 12 | RPM about 10% too high in `all_sensors` | 7 | Fixed |
| 13 | TMP117 won't sit flat on the hub | 8 | Fixed |
| 14 | ADXL345 shifts on its tape | 8 | Fixed |
| 15 | Fan rocks front to back in its brackets | 8 | Accepted |

---
## 1. "redefinition of `void setup()`"
 
**When:** 31 Oct 2026, step 1
 
**What happened:** the Arduino IDE refused to compile, complaining that `setup()` was defined twice.
 
**Why:** two sketches were open as tabs in the same sketch window. Arduino joins all tabs in a window into one program, so it saw two `setup()` and two `loop()` functions.
 
**Fix:** one program per sketch. Use **File → New Sketch** for each step, and keep each sketch in its own folder (as in [`firmware/`](../firmware)).
 
---

## 2. "Unable to verify flash chip connection"
 
**When:** 31 Oct 2026, step 1
 
**What happened:** the upload started, then failed.
 
**Why:** the board talks to the Mac through a USB chip (a CH9102). macOS's built-in driver for it is unreliable at the Arduino IDE's default upload speed (921,600 baud, i.e. bits per second).
 
**Fix:** **Tools → Upload Speed → 115200.** Uploads take a little longer but work every time.
 
---

## 3. The official USB driver won't install
 
**When:** 31 Oct 2026, step 1
 
**What happened:** while chasing problem 4, I tried installing the USB chip maker's (WCH) own driver. The Install button did nothing, and macOS said an extension "needs to be updated by the developer".
 
**Why:** the package contains an old-style system extension that current macOS blocks.
 
**Fix:** not installed, and not needed. Everything works on macOS's built-in driver at Upload Speed 115200 (problem 2). Don't lower your Mac's security settings to force it in - its not worth it.
 
---

## 4. Serial Monitor shows a few good lines, then garbage
 
**When:** 31 Oct 2026, step 1
 
**What happened:** the Arduino IDE's Serial Monitor showed about three correct lines, then garbled characters, over and over.
 
**Why:** the Serial Monitor and macOS's built-in driver for this board's USB chip don't get on. The board itself was fine: the RGB status light showed it never restarted.
 
**Fix:** read the output in **Terminal** instead:
```
screen /dev/cu.usbserial-XXXX 115200
```
Exit with **Ctrl+A, then K, then Y**. This only matters while building; the finished rig sends its data over Wi-Fi.

---
 
## 5. Output forms a diagonal "staircase"
 
**When:** 31 Oct 2026, step 1
 
**What happened:** in `screen`, each new line started where the previous one ended, so the text marched diagonally across the window.
 
**Why:** a line ending is really two instructions: "go back to the start of the line" (carriage return, `\r`) and "go down a line" (newline, `\n`). The sketches only sent `\n`, and `screen` takes both literally.
 
**Fix:** every sketch now ends lines with `\r\n`.
 
---

## 6. Upload fails: "port is busy"
 
**When:** 31 Oct 2026, step 1, and any time after
 
**What happened:** the upload failed straight away.
 
**Why:** `screen` was still open and holding the USB connection. Only one program can use it at a time.
 
**Fix:** exit `screen` (**Ctrl+A, K, Y**) before every upload. Unplugging and replugging USB also frees it.
 
---

## 7. "No such file or directory" for the port
 
**When:** 31 Oct 2026, step 1
 
**What happened:** the `/dev/cu.usbserial-…` port disappeared, and uploads failed.
 
**Why:** the ESP32 was still pushed into the black anti-static foam it was shipped in. The foam conducts electricity slightly, so it partly short-circuited the pins while powered.
 
**Fix:** take the board out of the foam before plugging it in. Only store it in foam when it's unplugged.
 
---

## 8. "AHT20 not found", then nothing more
 
**When:** 31 Oct 2026, step 2
 
**What happened:** the sketch printed `AHT20 not found` once and then went silent.
 
**Why:** the sensor wasn't connected when the sketch started, and the original code gave up permanently.
 
**Fix:**
- Connect sensors with **USB unplugged**, then plug in.
- Sketches now **retry** instead of giving up, so they recover once the sensor is connected.
- Added the **RGB status light**, so the board's state is visible without a screen: red = just started, green/blue = all OK, amber/blue = something missing.
---
 
## 9. Typing a speed sets the fan to 0%
 
**When:** 2 Nov 2026, step 6
 
**What happened:** typing e.g. `60` and Enter in `screen` set the speed to 60%, then immediately to 0%, and the fan wound down.
 
**Why:** the original code used `Serial.parseInt()`, which reads a number from what you type. Pressing Enter sends an extra invisible character, which `parseInt()` read as a second, empty number: 0.
 
**Fix:** replaced it with a simple line reader. It collects digits as you type, applies the value only when you press Enter, ignores empty input, shows what you're typing, and confirms with `>> duty set to 60%`.
 
---

## 10. RPM counted with no 12V connected
 
**When:** 2 Nov 2026, step 6, while investigating problem 11
 
**What happened:** with the 12V adapter unplugged, the ESP32 still counted pulses on the tach wire. They stopped if either the PWM or tach wire was pulled out.
 
**Why:** with the fan unpowered, the 3.3V speed-control signal leaks through the fan's electronics and comes out on its tach wire.
 
**Fix:** none needed. It's expected, and RPM readings only mean something when the fan has 12V.
 
---

## 11. RPM reads ~751,000
 
**When:** 2 Nov 2026, step 6
 
**What happened:** at 40% the RPM read about **751,000**. A software filter brought it down to 12,000–14,700, which was still wrong. Only at 100% was it correct (3,150 RPM). The wiring was checked and was correct.
 
**Why:** the PWM wire switches on and off 25,000 times a second, and it runs right next to the tach wire. Every switch induced a tiny spike on the tach wire, and the ESP32 counted each spike as a fan pulse. The numbers fit: 25,000 spikes a second works out to about 751,000 RPM. At 100% the PWM signal barely switches, so there were no spikes and the reading was clean.
 
**Fix:** the ESP32 has a built-in **hardware pulse counter** (called PCNT) with a **glitch filter**. Set to 10 microseconds, the filter ignores anything shorter than that. The spikes last well under 1 microsecond, so they're discarded; real fan pulses last milliseconds, so they're still counted. No extra parts needed.
 
**If it ever comes back:** a small capacitor between the tach row and ground would smooth the spikes out in hardware.
 
**Result after the fix:** 50% → 1,680 RPM · 60% → 2,010 · 100% → 3,180.
 
---

## 12. RPM about 10% too high in `all_sensors`
 
**When:** 2 Nov 2026, step 7
 
**What happened:** `all_sensors` showed RPM about 10% higher than `fan_test` at the same speed setting.
 
**Why:** RPM is worked out from "pulses counted in one second". Reading all the other sensors made each loop take a bit **longer** than one second, so more pulses were counted per "second" than really happened in one.
 
**Fix:** the sketch now measures how long actually passed since the last reading (in milliseconds) and scales the count to match.
 
---

## 13. TMP117 won't sit flat on the hub
 
**When:** 2 Nov 2026, step 8
 
**What happened:** I first tried mounting the TMP117 **chip side down**, so the chip would press against the hub, with thermal pad to fill the gap. But the two cable sockets stuck out much further than the chip, and the pad couldn't make up the difference. The board sat on its sockets and the chip didn't touch the hub.
 
**Why:** the STEMMA QT sockets are much taller than the temperature chip.
 
**Fix:** mounted it **back side down** instead, with a bit of thermal pad between the board and the hub, held in place with Kapton tape. Heat reaches the chip through the board rather than directly, so readings respond a little more slowly, but it's good enough for spotting the hub warming up over minutes.
 
---

## 14. ADXL345 shifts on its tape
 
**When:** 2 Nov 2026, step 8
 
**What happened:** the vibration sensor wouldn't stay put on double-sided tape.
 
**Why:** tape is soft and slightly springy, and the fan frame shakes. A sensor that can move adds its own wobble to the readings, and gives different readings each time it settles somewhere new.
 
**Fix:** **superglued** it to the top of the frame. It's also **off-centre**, because the fan's cable loops over the middle of the frame and leaves a bump; a flat mount mattered more than a centred one.
 
---

## 15. Fan rocks front to back
 
**When:** 2 Nov 2026, step 8
 
**What happened:** pushed in the direction of the airflow, the fan rocks slightly in its L-brackets. It doesn't rock side to side.
 
**Why:** each bracket only holds one face of the fan but lifts it off the wooden board. A thin strip of cardboard under the base helps with this space, but doesn't stop the rocking completely.
 
**Decision:** accepted. The models learn what's normal for **this** rig, rocking included. What matters is that the setup stays the same between recordings. Brackets on the front face too would stiffen it, if needed later.
 

---

## Phase 1 quick index

| # | Symptom | Part | Status |
| --- | --- | --- | --- |
| 16 | After a database outage: "the connection is closed", on every message, forever | Ingest service | Fixed |
| 17 | `ProgrammingError`: the query has 5 placeholders but 4 parameters | Ingest service | Fixed |
| 18 | Log line prints `%s` literally instead of the values | Ingest service | Fixed |
| 19 | `AttributeError: 'NoneType' object has no attribute 'execute'` after starting with the database down | Ingest service | Fixed |
| 20 | A test left a changed value (`next_reconnect_at`) behind for later tests | Ingest tests | Fixed |
| 21 | CSV backup of `readings` had only the header, no rows | Database backup | Fixed |

---

## 16. "The connection is closed" forever after an outage

**When:** 12 Nov 2026, database outage handling

**What happened:** I stopped the database, then started it again. The log said "database back", but every message after that failed with "the connection is closed". The service never recovered.

**Why:** `on_message` assigned the new connection with `conn = connect_db()`, but `conn` was not on its `global` line. In Python, assigning to a name inside a function makes a new **local** variable, unless the name is declared `global`. So the new connection lived only inside `on_message` and was thrown away when it returned. `handle_message` kept using the old, closed global `conn`. Reading a global needs nothing; assigning to one needs `global`.

**Fix:** `global conn, db_down_since, lost_messages, next_reconnect_at`.

---

## 17. 5 placeholders, 4 values

**When:** 12 Nov 2026, adding `raw_bytes` to `rejected_messages`

**What happened:** the first reject after the change failed with a `ProgrammingError` about the number of parameters.

**Why:** I added `raw_bytes` to `REJECT_COLS`, so `build_insert()` made 5 `%s` placeholders. The `conn.execute()` call in `reject()` still passed 4 values. The values must match the column list one for one, in the same order.

**Fix:** pass `msg.payload` (the exact bytes) in the third position, to match `REJECT_COLS`. `ProgrammingError` is not caught on purpose: it means a bug in my code, so it should stop the service loudly.

---

## 18. Log line prints `%s` literally

**When:** 13 Nov 2026, moving from `print` to `logging`

**What happened:** a log line showed the format text with `%s` in it, and the values were missing.

**Why:** I put the arguments inside the quotes, so they became part of the text. `logging` fills each `%s` from the arguments **after** the format string.

**Fix:** close the string, then pass the values: `log.info("database: %s, user: %s", db_name, db_user)`.

---

## 19. `NoneType` has no `execute` after starting with the database down

**When:** 13 Nov 2026, code review fix: start in the outage state

**What happened:** I started the service with the database stopped. The first message crashed it with `AttributeError: 'NoneType' object has no attribute 'execute'`.

**Why:** the startup `try` set `conn = None` and `db_down_since`, but the outage-state block (`db_down_since = None` and the others) came **after** it in the file. Top-level code runs top to bottom, so the later line reset `db_down_since` to `None`. `on_message` then thought the database was up and used `conn`, which was `None`.

**Fix:** move the outage-state block above the startup `try`. Tested: "database back after 19 s, 18 messages lost", then rows stored again.


---

## 20. A test left a changed value behind for later tests

**When:** 7 Dec 2026, reviewing the ingest unit tests

**What happened:** all the tests passed, but after `test_outage_starts_when_execute_fails`, `next_reconnect_at` stayed at 105.0 for every later test.

**Why:** `monkeypatch` puts back the original value after each test, but only for values that were set through `monkeypatch`. This test had no Arrange line for `next_reconnect_at`. `on_message` changed it, so nothing put it back. Nothing failed, because the later tests set their own value or did not check it, but a leftover value could make other tests fail depending on the order they run in.

**Fix:** add `monkeypatch.setattr(ingest, "next_reconnect_at", 0.0)` to the test. Rule: if the code under test changes a global, set that global with `monkeypatch` first, even if the starting value does not matter.

---

## 21. The CSV backup of `readings` was empty

**When:** 20 Dec 2026, backing up before deleting the test data

**What happened:** `\copy readings TO STDOUT WITH CSV HEADER` made a file of 135 bytes: the header line and no rows. The `pg_dump` backup was fine (20 MB).

**Why:** `readings` is a TimescaleDB hypertable. The table called `readings` is only a parent and holds no rows itself. The rows live in chunk tables underneath it. `\copy` with a table name reads only that table, so it found nothing. A query goes through TimescaleDB, which reads every chunk.

**Fix:** copy a query instead of the table name: `\copy (SELECT * FROM readings ORDER BY time) TO STDOUT WITH CSV HEADER`. The file was then 22 MB. Rule: on a hypertable, back up with a `SELECT`, and check the file size before deleting anything.