import simpy
import random
import json
import time
from collections import deque
from dataclasses import dataclass, asdict

import paho.mqtt.client as mqtt

# ============================================================
# MQTT CONFIG
# ============================================================

MQTT_BROKER = "localhost"
MQTT_PORT = 1883

MQTT_BASE_TOPIC = "factory/conveyor01"

mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

mqtt_client.will_set(
    f"{MQTT_BASE_TOPIC}/status",
    payload="offline",
    retain=True,
)

mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)

mqtt_client.loop_start()

mqtt_client.publish(
    f"{MQTT_BASE_TOPIC}/status",
    payload="online",
    retain=True,
)

# ============================================================
# TELEMETRY MODEL
# ============================================================


@dataclass
class Telemetry:

    timestamp: float

    machine_state: str
    alarm_state: str

    belt_speed_m_s: float
    target_speed_m_s: float

    load_pct: float

    motor_current_a: float
    power_kw: float

    motor_temperature_c: float

    vibration_mm_s: float

    throughput_items_min: float

    item_count: int

    jam_detected: bool

    bearing_health_pct: float
    motor_health_pct: float
    belt_health_pct: float

    resonance_zone: bool

    energy_kwh: float


# ============================================================
# REAL MACHINE SIMULATOR
# ============================================================


class ConveyorMachine:

    def __init__(self, env):

        self.env = env

        # ====================================================
        # MACHINE STATES
        # ====================================================

        self.state = "STOPPED"

        self.alarm_state = "NORMAL"

        self.machine_failed = False

        self.failure_reason = None

        # ====================================================
        # CONTROL INPUTS
        # ====================================================

        self.running = False

        self.target_speed = 1.0

        # ====================================================
        # PHYSICAL VARIABLES
        # ====================================================

        self.belt_speed = 0.0

        self.load_pct = 10.0

        self.motor_current = 0.0

        self.power_kw = 0.0

        self.motor_temperature = 25.0

        self.vibration = 1.0

        self.energy_kwh = 0.0

        self.jam_detected = False

        self.resonance_zone = False

        # ====================================================
        # PRODUCTION
        # ====================================================

        self.item_count = 0

        self.throughput = 0

        # ====================================================
        # MACHINE HEALTH
        # ====================================================

        self.bearing_health = 100.0

        self.motor_health = 100.0

        self.belt_health = 100.0

        # ====================================================
        # COMMAND QUEUE
        # ====================================================

        self.command_queue = deque()

        # ====================================================
        # MQTT
        # ====================================================

        mqtt_client.on_message = self.on_message

        mqtt_client.subscribe(f"{MQTT_BASE_TOPIC}/command/#")

    # ========================================================
    # MQTT CALLBACK
    # ========================================================

    def on_message(self, client, userdata, msg):

        topic = msg.topic

        payload = msg.payload.decode()

        self.command_queue.append((topic, payload))

    # ========================================================
    # HANDLE COMMANDS
    # ========================================================

    def handle_command(self, topic, payload):

        print(f"\nCOMMAND: {topic} -> {payload}")

        # ----------------------------------------------------
        # START
        # ----------------------------------------------------

        if topic.endswith("/start"):

            self.running = True

        # ----------------------------------------------------
        # STOP
        # ----------------------------------------------------

        elif topic.endswith("/stop"):

            self.running = False

        # ----------------------------------------------------
        # SET SPEED
        # ----------------------------------------------------

        elif topic.endswith("/set_speed"):

            speed = float(payload)

            self.target_speed = max(0.2, min(3.0, speed))

            print(f"Target speed = {self.target_speed}")

        # ----------------------------------------------------
        # MAINTENANCE
        # ----------------------------------------------------

        elif topic.endswith("/maintenance"):

            if not self.running:

                self.perform_maintenance()

        # ----------------------------------------------------
        # RESET FAULT
        # ----------------------------------------------------

        elif topic.endswith("/reset_fault"):

            self.reset_fault()

    # ========================================================
    # MAINTENANCE
    # ========================================================

    def perform_maintenance(self):

        self.bearing_health += 10

        self.motor_health += 8

        self.belt_health += 12

        self.bearing_health = min(100, self.bearing_health)

        self.motor_health = min(100, self.motor_health)

        self.belt_health = min(100, self.belt_health)

        self.motor_temperature = max(25, self.motor_temperature - 5)

        print("Maintenance completed")

    # ========================================================
    # RESET
    # ========================================================

    def reset_fault(self):

        self.machine_failed = False

        self.failure_reason = None

        self.state = "STOPPED"

        self.alarm_state = "NORMAL"

        self.jam_detected = False

        print("Fault reset")

    # ========================================================
    # MAIN PROCESS LOOP
    # ========================================================

    def process(self):

        while True:

            # =================================================
            # HANDLE COMMANDS
            # =================================================

            while self.command_queue:

                topic, payload = self.command_queue.popleft()

                self.handle_command(topic, payload)

            # =================================================
            # FAILURE MODE
            # =================================================

            if self.machine_failed:

                self.state = "FAILED"

                self.belt_speed = 0

                yield self.env.timeout(1)

                continue

            # =================================================
            # RUNNING MODE
            # =================================================

            if self.running:

                self.state = "RUNNING"

                self.update_speed()

                self.update_load()

                self.update_motor()

                self.update_temperature()

                self.update_vibration()

                self.update_belt_behavior()

                self.update_degradation()

                self.generate_production()

                self.check_jam_conditions()

                self.evaluate_alarms()

                self.evaluate_failures()

            # =================================================
            # STOPPED MODE
            # =================================================

            else:

                self.state = "STOPPED"

                self.cool_down()

                self.slow_down()

            yield self.env.timeout(1)

    # ========================================================
    # SPEED DYNAMICS
    # ========================================================

    def update_speed(self):

        # Realistic soft acceleration

        speed_error = self.target_speed - self.belt_speed

        max_acceleration = 0.01

        delta = max(-max_acceleration, min(max_acceleration, speed_error))

        self.belt_speed += delta

    # ========================================================
    # LOAD MODEL
    # ========================================================

    def update_load(self):

        base_load = self.belt_speed * 18

        wear_penalty = (100 - self.bearing_health) * 0.12 + (
            100 - self.belt_health
        ) * 0.08

        jam_penalty = 30 if self.jam_detected else 0

        self.load_pct = base_load + wear_penalty + jam_penalty

        self.load_pct += random.gauss(0, 1)

        self.load_pct = max(0, min(120, self.load_pct))

    # ========================================================
    # MOTOR MODEL
    # ========================================================

    def update_motor(self):

        efficiency = self.motor_health / 100

        load_factor = self.load_pct / 100

        self.motor_current = (2 + self.belt_speed * 3 + load_factor * 6) / efficiency

        self.motor_current += random.gauss(0, 0.15)

        self.power_kw = (self.motor_current * 400 * 1.732 * 0.88) / 1000

        self.energy_kwh += self.power_kw / 3600

    # ========================================================
    # TEMPERATURE MODEL
    # ========================================================

    def update_temperature(self):

        # Stable thermal dynamics

        thermal_generation = self.motor_current * 0.025 + self.load_pct * 0.003

        cooling = (self.motor_temperature - 25) * 0.02

        self.motor_temperature += thermal_generation - cooling + random.gauss(0, 0.02)

    # ========================================================
    # VIBRATION MODEL
    # ========================================================

    def update_vibration(self):

        resonance = 0

        self.resonance_zone = False

        # Dangerous resonance region

        if 1.8 < self.belt_speed < 2.2:

            resonance = 2.5

            self.resonance_zone = True

        bearing_component = (100 - self.bearing_health) * 0.025

        load_component = self.load_pct * 0.01

        jam_component = 2 if self.jam_detected else 0

        self.vibration = (
            1
            + bearing_component
            + load_component
            + resonance
            + jam_component
            + random.gauss(0, 0.03)
        )

    # ========================================================
    # BELT BEHAVIOR
    # ========================================================

    def update_belt_behavior(self):

        traction_limit = self.belt_health / 100

        mechanical_load = self.load_pct / 100

        # Mild slip only under severe overload

        if mechanical_load > traction_limit * 1.15:

            self.belt_speed *= 0.997

    # ========================================================
    # DEGRADATION MODEL
    # ========================================================

    def update_degradation(self):

        # ----------------------------------------------------
        # Normal operation:
        # very slow degradation over many hours
        # ----------------------------------------------------

        bearing_wear = 0.000015 + self.vibration * 0.00001

        motor_wear = 0.00001 + self.motor_current * 0.000005

        belt_wear = 0.000012 + self.load_pct * 0.000003

        # ----------------------------------------------------
        # Aggressive operation accelerates wear
        # ----------------------------------------------------

        if self.belt_speed > 2.4:

            bearing_wear *= 4

            motor_wear *= 4

            belt_wear *= 3

        # ----------------------------------------------------
        # Resonance region is dangerous
        # ----------------------------------------------------

        if self.resonance_zone:

            bearing_wear *= 8

        # ----------------------------------------------------
        # High temperature damages motor
        # ----------------------------------------------------

        if self.motor_temperature > 80:

            motor_wear *= 6

        # ----------------------------------------------------
        # High vibration accelerates wear
        # ----------------------------------------------------

        if self.vibration > 8:

            bearing_wear *= 5

            belt_wear *= 3

        # ----------------------------------------------------
        # Apply wear
        # ----------------------------------------------------

        self.bearing_health -= bearing_wear

        self.motor_health -= motor_wear

        self.belt_health -= belt_wear

        # ----------------------------------------------------
        # Clamp
        # ----------------------------------------------------

        self.bearing_health = max(0, self.bearing_health)

        self.motor_health = max(0, self.motor_health)

        self.belt_health = max(0, self.belt_health)

    # ========================================================
    # PRODUCTION MODEL
    # ========================================================

    def generate_production(self):

        if self.jam_detected:
            return

        production_rate = self.belt_speed * 2

        produced = int(random.uniform(production_rate * 0.7, production_rate * 1.3))

        self.item_count += produced

        self.throughput = produced * 60

    # ========================================================
    # JAM MODEL
    # ========================================================

    def check_jam_conditions(self):

        if self.jam_detected:

            # Small probability to clear itself

            if random.random() < 0.005:

                self.jam_detected = False

            return

        # Jams should emerge gradually

        jam_risk = (
            self.vibration * 0.001
            + (100 - self.bearing_health) * 0.0003
            + (self.load_pct / 100) * 0.002
        )

        # Very high speed is risky

        if self.belt_speed > 2.5:

            jam_risk *= 4

        if jam_risk > 0.025:

            self.jam_detected = True

            print("\nJAM DETECTED")

    # ========================================================
    # COOL DOWN
    # ========================================================

    def cool_down(self):

        self.motor_temperature -= (self.motor_temperature - 25) * 0.03

        self.motor_temperature = max(25, self.motor_temperature)

    # ========================================================
    # SLOW DOWN
    # ========================================================

    def slow_down(self):

        self.belt_speed *= 0.96

        if self.belt_speed < 0.01:

            self.belt_speed = 0

    # ========================================================
    # ALARMS
    # ========================================================

    def evaluate_alarms(self):

        self.alarm_state = "NORMAL"

        if self.motor_temperature > 90:

            self.alarm_state = "HIGH_TEMPERATURE"

        elif self.motor_current > 20:

            self.alarm_state = "HIGH_CURRENT"

        elif self.vibration > 10:

            self.alarm_state = "HIGH_VIBRATION"

        elif self.jam_detected:

            self.alarm_state = "JAM_DETECTED"

        elif self.resonance_zone:

            self.alarm_state = "RESONANCE_WARNING"

    # ========================================================
    # FAILURES
    # ========================================================

    def evaluate_failures(self):

        # Catastrophic failures should happen
        # only after prolonged abuse

        if self.motor_temperature >= 140:

            self.machine_failed = True

            self.failure_reason = "Motor burnout"

        elif self.bearing_health <= 1:

            self.machine_failed = True

            self.failure_reason = "Bearing collapse"

        elif self.vibration >= 22:

            self.machine_failed = True

            self.failure_reason = "Mechanical instability"

        elif self.belt_health <= 1:

            self.machine_failed = True

            self.failure_reason = "Belt rupture"

        if self.machine_failed:

            print("\n===================================")
            print(" MACHINE FAILURE ")
            print("===================================\n")

            print(self.failure_reason)

            mqtt_client.publish(
                f"{MQTT_BASE_TOPIC}/failure_reason",
                payload=self.failure_reason,
                retain=True,
            )

            mqtt_client.publish(
                f"{MQTT_BASE_TOPIC}/status",
                payload="FAILED",
                retain=True,
            )

    # ========================================================
    # TELEMETRY
    # ========================================================

    def telemetry(self):

        while True:

            payload = Telemetry(
                timestamp=self.env.now,
                machine_state=self.state,
                alarm_state=self.alarm_state,
                belt_speed_m_s=round(self.belt_speed, 2),
                target_speed_m_s=round(self.target_speed, 2),
                load_pct=round(self.load_pct, 2),
                motor_current_a=round(self.motor_current, 2),
                power_kw=round(self.power_kw, 2),
                motor_temperature_c=round(self.motor_temperature, 2),
                vibration_mm_s=round(self.vibration, 2),
                throughput_items_min=round(self.throughput, 2),
                item_count=self.item_count,
                jam_detected=self.jam_detected,
                bearing_health_pct=round(self.bearing_health, 2),
                motor_health_pct=round(self.motor_health, 2),
                belt_health_pct=round(self.belt_health, 2),
                resonance_zone=self.resonance_zone,
                energy_kwh=round(self.energy_kwh, 3),
            )

            data = asdict(payload)

            # JSON telemetry

            mqtt_client.publish(f"{MQTT_BASE_TOPIC}/telemetry", json.dumps(data))

            # Individual tags

            for key, value in data.items():

                mqtt_client.publish(f"{MQTT_BASE_TOPIC}/{key}", str(value))

            mqtt_client.publish(f"{MQTT_BASE_TOPIC}/heartbeat", int(time.time()))

            print(json.dumps(data, indent=2))

            yield self.env.timeout(1)


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    env = simpy.Environment()

    conveyor = ConveyorMachine(env)

    env.process(conveyor.process())

    env.process(conveyor.telemetry())

    print("\n===================================")
    print(" REALISTIC CONVEYOR MACHINE ")
    print("===================================\n")

    print("AVAILABLE COMMANDS:\n")

    print("mosquitto_pub -t " "'factory/conveyor01/command/start' " "-m '1'")

    print("mosquitto_pub -t " "'factory/conveyor01/command/stop' " "-m '1'")

    print("mosquitto_pub -t " "'factory/conveyor01/command/set_speed' " "-m '1.2'")

    print("mosquitto_pub -t " "'factory/conveyor01/command/maintenance' " "-m '1'")

    print("mosquitto_pub -t " "'factory/conveyor01/command/reset_fault' " "-m '1'")

    print()

    try:

        env.run()

    except KeyboardInterrupt:

        print("\nManual shutdown")

    finally:

        mqtt_client.publish(
            f"{MQTT_BASE_TOPIC}/status",
            payload="offline",
            retain=True,
        )

        mqtt_client.loop_stop()

        mqtt_client.disconnect()

        print("MQTT disconnected")
