import replay


class FakeClock:
    """Stands in for the time module: sleeping only moves the clock forward."""

    def __init__(self):
        self.now = 100.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeClient:
    """Records every publish() call instead of sending to MQTT."""

    def __init__(self):
        self.calls = []

    def publish(self, topic, text):
        self.calls.append((topic, text))


def test_publish_row_sends_json_to_the_fans_topic():
    client = FakeClient()
    mqtt_id = "sim1"
    payload = {"rpm": 900}

    replay.publish_row(client, mqtt_id, payload)

    assert client.calls == [("rig/sim1/features", '{"rpm": 900}')]


def test_replay_rows_sends_one_row_per_interval(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(replay, "time", clock)
    rows = [{"rpm": 900}, {"rpm": 910}, {"rpm": 920}]
    sent = []

    replay.replay_rows(rows, lambda row: sent.append((clock.now, row)), 1)

    assert len(sent) == 3
    assert sent == [(100.0, {"rpm": 900}), (101.0, {"rpm": 910}), (102.0, {"rpm": 920})]


def test_slow_send_does_not_delay_later_rows(monkeypatch):
    clock = FakeClock()
    monkeypatch.setattr(replay, "time", clock)
    rows = [{"rpm": 900}, {"rpm": 910}, {"rpm": 920}]
    sent = []

    def slow_send(row):
        sent.append((clock.now, row))
        clock.sleep(0.25)

    replay.replay_rows(rows, slow_send, 1)

    assert len(sent) == 3
    assert sent == [(100.0, {"rpm": 900}), (101.0, {"rpm": 910}), (102.0, {"rpm": 920})]
