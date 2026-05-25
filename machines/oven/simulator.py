import json
import random
import time
import paho.mqtt.client as mqtt

BROKER = "mosquitto"

TELEMETRY_TOPIC = "factory/oven01/telemetry"
COMMAND_TOPIC = "factory/oven01/commands"

oven_temperature = 85
humidity = 15
airflow = 70
status = "running"

client = mqtt.Client()


def on_message(client, userdata, msg):
    global oven_temperature, status

    payload = json.loads(msg.payload.decode())

    command = payload.get("command")

    if command == "set_temperature":
        oven_temperature = payload.get("value", oven_temperature)

    elif command == "stop":
        status = "stopped"

    elif command == "start":
        status = "running"


client.on_message = on_message

client.connect(BROKER, 1883, 60)
client.subscribe(COMMAND_TOPIC)
client.loop_start()

while True:

    humidity += random.uniform(-1, 1)
    airflow += random.uniform(-2, 2)

    telemetry = {
        "machine": "oven01",
        "temperature": round(oven_temperature, 2),
        "humidity": round(humidity, 2),
        "airflow": round(airflow, 2),
        "status": status,
    }

    client.publish(TELEMETRY_TOPIC, json.dumps(telemetry))

    print("OVEN:", telemetry)

    time.sleep(2)
