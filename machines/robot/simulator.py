import json
import random
import time
import paho.mqtt.client as mqtt

TELEMETRY_TOPIC = "factory/robot01/telemetry"
COMMAND_TOPIC = "factory/robot01/commands"

position = 0
load_weight = 5
fault = False
status = "running"

client = mqtt.Client()


def on_message(client, userdata, msg):
    global position, status

    payload = json.loads(msg.payload.decode())

    command = payload.get("command")

    if command == "move_to":
        position = payload.get("value", position)

    elif command == "stop":
        status = "stopped"

    elif command == "start":
        status = "running"


client.on_message = on_message

client.connect(BROKER, 1883, 60)
client.subscribe(COMMAND_TOPIC)
client.loop_start()

while True:

    load_weight += random.uniform(-0.5, 0.5)

    if random.random() < 0.01:
        fault = True
    else:
        fault = False

    telemetry = {
        "machine": "robot01",
        "position": position,
        "load_weight": round(load_weight, 2),
        "fault": fault,
        "status": status,
    }

    client.publish(TELEMETRY_TOPIC, json.dumps(telemetry))

    print("ROBOT:", telemetry)

    time.sleep(2)
