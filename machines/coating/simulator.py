import json
import random
import time

import paho.mqtt.client as mqtt

BROKER = "mosquitto"

TELEMETRY_TOPIC = "factory/coating01/telemetry"
COMMAND_TOPIC = "factory/coating01/commands"

roller_speed = 80
pressure = 12
coating_thickness = 0.25
status = "running"

client = mqtt.Client()


def on_message(client, userdata, msg):
    global roller_speed, status

    payload = json.loads(msg.payload.decode())

    command = payload.get("command")

    if command == "set_speed":
        roller_speed = payload.get("value", roller_speed)

    elif command == "stop":
        status = "stopped"

    elif command == "start":
        status = "running"


client.on_message = on_message

client.connect(BROKER, 1883, 60)
client.subscribe(COMMAND_TOPIC)
client.loop_start()

while True:

    coating_thickness += random.uniform(-0.01, 0.01)
    pressure += random.uniform(-0.5, 0.5)

    telemetry = {
        "machine": "coating01",
        "roller_speed": roller_speed,
        "pressure": round(pressure, 2),
        "coating_thickness": round(coating_thickness, 3),
        "status": status,
    }

    client.publish(TELEMETRY_TOPIC, json.dumps(telemetry))

    print("COATING:", telemetry)

    time.sleep(2)
