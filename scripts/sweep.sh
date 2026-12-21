#!/usr/bin/env bash
# Step the fan up and down through duty levels, holding each step, and log a timestamp at each change.
# Run time: 21 holds (one 0% start hold + 4 sweeps x 5 steps) x HOLD_MIN.
# At HOLD_MIN=25 that is 525 min, about 8 h 45 min.
#
# Run with the broker and ingest service up:
#   chmod +x scripts/sweep.sh    (once)
#   caffeinate -i ./scripts/sweep.sh | tee -a ~/sweep_YYYY-MM-DD.log
# caffeinate keeps the Mac awake; tee shows the output and saves it to a log.
# Then check: SELECT * FROM readings;
HOST="${MQTT_HOST:-localhost}"

HOLD_MIN=25
UP="20 40 60 80 100"
DOWN="80 60 40 20 0"

echo "$(date -u '+%Y-%m-%d %H:%M:%S') Sweep starting on $HOST, $HOLD_MIN min per step"

# Start from a known state: 0% and hold it.
DUTY=0
mosquitto_pub -h "$HOST" -t rig/fan1/cmd -m "$DUTY"
echo "$(date -u '+%Y-%m-%d %H:%M:%S') Duty $DUTY"
sleep $(( HOLD_MIN * 60 ))

for STEPS in "$UP" "$DOWN" "$UP" "$DOWN"; do
    echo "$(date -u '+%Y-%m-%d %H:%M:%S') Sweep: $STEPS"

    for DUTY in $STEPS; do
        mosquitto_pub -h "$HOST" -t rig/fan1/cmd -m "$DUTY"
        echo "$(date -u '+%Y-%m-%d %H:%M:%S') Duty $DUTY"
        sleep $(( HOLD_MIN * 60 ))
    done
done

echo "$(date -u '+%Y-%m-%d %H:%M:%S') Sweep complete"