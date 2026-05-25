import json
import random
import time

import paho.mqtt.client as mqtt

BROKER = "mosquitto"
TOPIC = "factory/machine01/telemetry"

client = mqtt.Client()
client.connect(BROKER, 1883, 60)

while True:

    payload = {
        "temperature": random.randint(60, 90),
        "rpm": random.randint(1000, 2000),
        "status": "running",
    }

    client.publish(TOPIC, json.dumps(payload))

    print("Published:", payload)

    time.sleep(2)
