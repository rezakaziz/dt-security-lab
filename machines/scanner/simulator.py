import json
import random
import time

import paho.mqtt.client as mqtt

BROKER = "mosquitto"

TELEMETRY_TOPIC = "factory/scanner01/telemetry"

client = mqtt.Client()
client.connect(BROKER, 1883, 60)

while True:

    defect_detected = random.random() < 0.03

    telemetry = {
        "machine": "scanner01",
        "voltage": round(random.uniform(3.5, 4.2), 2),
        "quality_score": round(random.uniform(85, 100), 2),
        "defect_detected": defect_detected,
    }

    client.publish(TELEMETRY_TOPIC, json.dumps(telemetry))

    print("SCANNER:", telemetry)

    time.sleep(2)
