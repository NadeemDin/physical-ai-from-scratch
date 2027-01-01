import replay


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
