import simpy
import random
import json
import math
import time
from collections import deque
from dataclasses import dataclass, asdict

import paho.mqtt.client as mqtt

# ============================================================
# MQTT CONFIGURATION
# ============================================================

MQTT_BROKER = "localhost"
MQTT_PORT = 1883
MQTT_BASE_TOPIC = "battery/mixer01"

mqtt_client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)

mqtt_client.will_set(f"{MQTT_BASE_TOPIC}/status", payload="offline", retain=True)

mqtt_client.connect(MQTT_BROKER, MQTT_PORT, 60)

mqtt_client.loop_start()

mqtt_client.publish(f"{MQTT_BASE_TOPIC}/status", payload="online", retain=True)


# ============================================================
# TELEMETRY MODEL
# ============================================================


@dataclass
class Telemetry:

    timestamp: float

    machine_state: str
    alarm_state: str

    rpm: float
    torque_nm: float

    slurry_temperature_c: float
    jacket_temperature_c: float

    viscosity_cp: float

    motor_current_a: float
    power_kw: float

    vibration_mm_s: float

    bearing_health_pct: float
    motor_health_pct: float
    impeller_health_pct: float
    cooling_efficiency_pct: float

    batch_progress_pct: float

    temperature_trend: float
    vibration_trend: float
    current_trend: float


# ============================================================
# MIXER
# ============================================================


class CathodeMixer:

    def __init__(self, env):

        self.env = env

        # ====================================================
        # STATES
        # ====================================================

        self.state = "IDLE"

        self.alarm_state = "NORMAL"

        self.machine_failed = False

        self.failure_reason = None

        # ====================================================
        # PROCESS PARAMETERS
        # ====================================================

        self.target_rpm = 120

        self.batch_duration = 7200

        self.batch_mass = 1800

        self.solid_loading = 68

        # ====================================================
        # PROCESS VARIABLES
        # ====================================================

        self.rpm = 0

        self.temperature = 25.0

        self.jacket_temperature = 20.0

        self.viscosity = 3500.0

        self.torque = 0.0

        self.motor_current = 0.0

        self.power_kw = 0.0

        self.vibration = 1.5

        self.batch_progress = 0

        # ====================================================
        # HEALTH VARIABLES
        # ====================================================

        self.bearing_health = 100.0

        self.motor_health = 100.0

        self.impeller_health = 100.0

        self.cooling_efficiency = 100.0

        # ====================================================
        # CONTROL SYSTEMS
        # ====================================================

        self.cooling_override = False

        self.reduced_speed_mode = False

        self.maintenance_mode = False

        self.emergency_cooling = False

        # ====================================================
        # TREND HISTORY
        # ====================================================

        self.temperature_history = deque(maxlen=120)

        self.vibration_history = deque(maxlen=120)

        self.current_history = deque(maxlen=120)

        # ====================================================
        # MQTT COMMANDS
        # ====================================================

        mqtt_client.on_message = self.on_message

        mqtt_client.subscribe(f"{MQTT_BASE_TOPIC}/command/#")

    # ========================================================
    # MQTT COMMAND HANDLER
    # ========================================================

    def on_message(self, client, userdata, msg):

        topic = msg.topic

        payload = msg.payload.decode()

        print(f"\nCOMMAND RECEIVED: {topic} -> {payload}")

        # ----------------------------------------------------
        # Reduce speed
        # ----------------------------------------------------

        if topic.endswith("/reduce_speed"):

            self.reduced_speed_mode = True

            self.target_rpm = max(60, self.target_rpm - 20)

            print("Reduced speed mode activated")

        # ----------------------------------------------------
        # Emergency cooling
        # ----------------------------------------------------

        elif topic.endswith("/emergency_cooling"):

            self.emergency_cooling = True

            print("Emergency cooling activated")

        # ----------------------------------------------------
        # Maintenance
        # ----------------------------------------------------

        elif topic.endswith("/maintenance"):

            self.maintenance_mode = True

            print("Maintenance mode activated")

            self.bearing_health += 20
            self.motor_health += 15
            self.impeller_health += 10

            self.bearing_health = min(100, self.bearing_health)

            self.motor_health = min(100, self.motor_health)

            self.impeller_health = min(100, self.impeller_health)

        # ----------------------------------------------------
        # Restore cooling
        # ----------------------------------------------------

        elif topic.endswith("/restore_cooling"):

            self.cooling_efficiency += 15

            self.cooling_efficiency = min(100, self.cooling_efficiency)

            print("Cooling efficiency restored")

    # ========================================================
    # MAIN PROCESS
    # ========================================================

    def process(self):

        while not self.machine_failed:

            self.state = "LOADING"

            yield self.env.timeout(60)

            self.state = "STARTUP"

            for _ in range(30):

                self.rpm += self.target_rpm / 30

                yield self.env.timeout(1)

            self.state = "RUNNING"

            batch_start = self.env.now

            while self.env.now - batch_start < self.batch_duration:

                elapsed = self.env.now - batch_start

                self.batch_progress = (elapsed / self.batch_duration) * 100

                self.update_rheology()

                self.update_torque()

                self.update_temperature()

                self.update_motor()

                self.update_vibration()

                self.update_bearing_degradation()

                self.update_motor_degradation()

                self.update_impeller_degradation()

                self.update_cooling_degradation()

                self.update_trends()

                self.evaluate_warnings()

                self.evaluate_failures()

                if self.machine_failed:
                    break

                yield self.env.timeout(1)

            if self.machine_failed:
                break

            self.state = "SHUTDOWN"

            for _ in range(30):

                self.rpm -= self.target_rpm / 30

                self.rpm = max(0, self.rpm)

                yield self.env.timeout(1)

            self.state = "CLEANING"

            yield self.env.timeout(180)

            self.reset_batch()

        # ====================================================
        # FAILURE
        # ====================================================

        self.state = "BREAKDOWN"

        self.rpm = 0

        self.torque = 0

        self.motor_current = 0

        self.power_kw = 0

        print("\n===================================")
        print(" MACHINE FAILURE DETECTED ")
        print("===================================\n")

        print(self.failure_reason)

        print("\n===================================")
        print(" SIMULATION STOPPED ")
        print("===================================\n")

        mqtt_client.publish(
            f"{MQTT_BASE_TOPIC}/failure_reason",
            payload=self.failure_reason,
            retain=True,
        )

        mqtt_client.publish(f"{MQTT_BASE_TOPIC}/status", payload="FAILED", retain=True)

        self.env.exit()

    # ========================================================
    # PHYSICS
    # ========================================================

    def update_rheology(self):

        thermal_softening = math.exp(-0.028 * (self.temperature - 25))

        shear_rate = self.rpm * 0.18

        shear_thinning = 1 / (1 + 0.0006 * shear_rate)

        impeller_factor = 1 / (self.impeller_health / 100)

        structure_growth = random.uniform(0.5, 1.5)

        self.viscosity += structure_growth * impeller_factor

        self.viscosity *= thermal_softening

        self.viscosity *= shear_thinning

        self.viscosity = max(1200, self.viscosity)

    # ========================================================
    # TORQUE
    # ========================================================

    def update_torque(self):

        viscosity_load = 0.009 * self.viscosity

        rpm_load = 0.14 * self.rpm

        bearing_friction = (100 - self.bearing_health) * 0.22

        impeller_drag = (100 - self.impeller_health) * 0.15

        self.torque = (
            viscosity_load
            + rpm_load
            + bearing_friction
            + impeller_drag
            + random.gauss(0, 0.8)
        )

    # ========================================================
    # TEMPERATURE
    # ========================================================

    def update_temperature(self):

        shear_heating = 0.00055 * self.rpm * self.torque

        friction_heating = (100 - self.bearing_health) * 0.012

        cooling_factor = self.cooling_efficiency / 100

        if self.emergency_cooling:
            cooling_factor *= 1.8

        cooling = 0.05 * cooling_factor * (self.temperature - self.jacket_temperature)

        self.temperature += (
            shear_heating + friction_heating - cooling + random.gauss(0, 0.03)
        )

    # ========================================================
    # MOTOR
    # ========================================================

    def update_motor(self):

        motor_efficiency = self.motor_health / 100

        self.motor_current = (0.2 * self.torque) / motor_efficiency + random.gauss(
            0, 0.2
        )

        self.power_kw = (self.motor_current * 400 * 1.732 * 0.91) / 1000

    # ========================================================
    # VIBRATION
    # ========================================================

    def update_vibration(self):

        bearing_component = (100 - self.bearing_health) * 0.075

        impeller_component = (100 - self.impeller_health) * 0.055

        imbalance_component = self.rpm * 0.002

        self.vibration = (
            1.5
            + bearing_component
            + impeller_component
            + imbalance_component
            + random.gauss(0, 0.05)
        )

    # ========================================================
    # DEGRADATION
    # ========================================================

    def update_bearing_degradation(self):

        thermal_stress = max(0, self.temperature - 45) * 0.00005

        mechanical_stress = self.torque * 0.00007

        vibration_stress = self.vibration * 0.00005

        wear_rate = thermal_stress + mechanical_stress + vibration_stress

        if self.reduced_speed_mode:
            wear_rate *= 0.6

        if self.maintenance_mode:
            wear_rate *= 0.2

        self.bearing_health -= wear_rate

        self.bearing_health = max(0, self.bearing_health)

    def update_motor_degradation(self):

        degradation = (
            self.motor_current * 0.00003 + max(0, self.temperature - 55) * 0.00004
        )

        if self.reduced_speed_mode:
            degradation *= 0.5

        self.motor_health -= degradation

        self.motor_health = max(0, self.motor_health)

    def update_impeller_degradation(self):

        degradation = self.viscosity * 0.000003 + self.rpm * 0.000015

        if self.reduced_speed_mode:
            degradation *= 0.7

        self.impeller_health -= degradation

        self.impeller_health = max(0, self.impeller_health)

    def update_cooling_degradation(self):

        fouling_rate = max(0, self.temperature - 40) * 0.00003

        self.cooling_efficiency -= fouling_rate

        self.cooling_efficiency = max(35, self.cooling_efficiency)

    # ========================================================
    # TRENDS
    # ========================================================

    def update_trends(self):

        self.temperature_history.append(self.temperature)

        self.vibration_history.append(self.vibration)

        self.current_history.append(self.motor_current)

    def compute_trend(self, history):

        if len(history) < 10:
            return 0

        return (history[-1] - history[0]) / len(history)

    # ========================================================
    # WARNINGS
    # ========================================================

    def evaluate_warnings(self):

        previous_alarm = self.alarm_state

        self.alarm_state = "NORMAL"

        if self.temperature > 55:

            self.alarm_state = "HIGH_TEMPERATURE_WARNING"

        if self.vibration > 6:

            self.alarm_state = "HIGH_VIBRATION_WARNING"

        if self.motor_current > 22:

            self.alarm_state = "HIGH_CURRENT_WARNING"

        if self.bearing_health < 50:

            self.alarm_state = "BEARING_DEGRADATION_WARNING"

        # ----------------------------------------------------
        # Sleep 2 seconds only when alert changes
        # ----------------------------------------------------

        if self.alarm_state != "NORMAL" and self.alarm_state != previous_alarm:

            print(f"\nALERT DETECTED: {self.alarm_state}")

            time.sleep(2)

    # ========================================================
    # FAILURES
    # ========================================================

    def evaluate_failures(self):

        if self.bearing_health <= 1:

            self.machine_failed = True

            self.failure_reason = "Catastrophic bearing failure."

        elif self.temperature >= 95:

            self.machine_failed = True

            self.failure_reason = "Thermal runaway."

        elif self.motor_health <= 2:

            self.machine_failed = True

            self.failure_reason = "Motor burnout."

        elif self.vibration >= 16:

            self.machine_failed = True

            self.failure_reason = "Critical mechanical instability."

    # ========================================================
    # TELEMETRY
    # ========================================================

    def telemetry(self):

        while not self.machine_failed:

            payload = Telemetry(
                timestamp=self.env.now,
                machine_state=self.state,
                alarm_state=self.alarm_state,
                rpm=round(self.rpm, 2),
                torque_nm=round(self.torque, 2),
                slurry_temperature_c=round(self.temperature, 2),
                jacket_temperature_c=round(self.jacket_temperature, 2),
                viscosity_cp=round(self.viscosity, 2),
                motor_current_a=round(self.motor_current, 2),
                power_kw=round(self.power_kw, 2),
                vibration_mm_s=round(self.vibration, 2),
                bearing_health_pct=round(self.bearing_health, 2),
                motor_health_pct=round(self.motor_health, 2),
                impeller_health_pct=round(self.impeller_health, 2),
                cooling_efficiency_pct=round(self.cooling_efficiency, 2),
                batch_progress_pct=round(self.batch_progress, 2),
                temperature_trend=round(
                    self.compute_trend(self.temperature_history), 5
                ),
                vibration_trend=round(self.compute_trend(self.vibration_history), 5),
                current_trend=round(self.compute_trend(self.current_history), 5),
            )

            data = asdict(payload)

            mqtt_client.publish(f"{MQTT_BASE_TOPIC}/telemetry", json.dumps(data))

            for key, value in data.items():

                mqtt_client.publish(f"{MQTT_BASE_TOPIC}/{key}", str(value))

            mqtt_client.publish(f"{MQTT_BASE_TOPIC}/heartbeat", int(time.time()))

            print(json.dumps(data, indent=2))

            yield self.env.timeout(1)

    # ========================================================
    # RESET
    # ========================================================

    def reset_batch(self):

        self.state = "IDLE"

        self.rpm = 0

        self.temperature = 25

        self.viscosity = 3500

        self.torque = 0

        self.motor_current = 0

        self.power_kw = 0

        self.batch_progress = 0


# ============================================================
# MAIN
# ============================================================

if __name__ == "__main__":

    env = simpy.Environment()

    mixer = CathodeMixer(env)

    env.process(mixer.process())

    env.process(mixer.telemetry())

    try:

        print("\n===================================")
        print(" REALISTIC CATHODE MIXER SIMULATOR ")
        print(" MQTT command system enabled ")
        print("===================================\n")

        print("AVAILABLE COMMANDS:\n")

        print("mosquitto_pub -t " "'battery/mixer01/command/reduce_speed' " "-m '1'")

        print(
            "mosquitto_pub -t " "'battery/mixer01/command/emergency_cooling' " "-m '1'"
        )

        print("mosquitto_pub -t " "'battery/mixer01/command/maintenance' " "-m '1'")

        print("mosquitto_pub -t " "'battery/mixer01/command/restore_cooling' " "-m '1'")

        print()

        env.run()

    except KeyboardInterrupt:

        print("\nManual shutdown requested\n")

    finally:

        mqtt_client.publish(f"{MQTT_BASE_TOPIC}/status", payload="offline", retain=True)

        mqtt_client.loop_stop()

        mqtt_client.disconnect()

        print("MQTT disconnected")
