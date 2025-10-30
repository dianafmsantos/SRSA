import paho.mqtt.client as mqtt
import socket
from collections import defaultdict
import time
import json

GROUP_ID = "21"
BROKER = "10.6.1.9"
PORT = 1883

TOPIC_CONTROL = f"{GROUP_ID}/internal/commands"
UDP_IP = "127.0.0.1"
UDP_PORT = 5005

class AlertManager:
    def __init__(self):
        self.machine_alerts = defaultdict(list)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.load_limits()
        
    def load_limits(self): #limites que estão no ficheiro interfals.cfg
        try:
            with open("intervals.cfg", "r") as f:
                lines = f.readlines()
                self.limits = {
                    "rpm": tuple(map(float, lines[0].split("#")[0].split()[:2])),
                    "coolant_temp": tuple(map(float, lines[1].split("#")[0].split()[:2])),
                    "oil_pressure": tuple(map(float, lines[2].split("#")[0].split()[:2])),
                    "battery_potential": tuple(map(float, lines[3].split("#")[0].split()[:2])),
                    "consumption": tuple(map(float, lines[4].split("#")[0].split()[:2]))
                }
        except Exception as e:
            print(f"Error loading limits: {e}")
            exit(1)

    def on_connect(self, client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            print("Alert Manager connected!")
            client.subscribe(TOPIC_CONTROL)
        else:
            print(f"Connection failed with code {reason_code}")

    def on_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload.decode())
            machine_id = data["machine_id"]
            timestamp = time.time()

            for param in ["rpm", "coolant_temp", "oil_pressure", "battery_potential", "consumption"]:
                if param in data:
                    value = data[param]
                    if self.is_abnormal(param, value):
                        self.machine_alerts[machine_id].append((timestamp, param))

            self.machine_alerts[machine_id] = [
                (t, p) for t, p in self.machine_alerts[machine_id] 
                if timestamp - t <= 120
            ]

            self.evaluate_machine_health(machine_id)
        except Exception as e:
            print(f"Error processing message: {e}")

    def is_abnormal(self, parameter, value):
        low, high = self.limits.get(parameter, (None, None))
        if low is None or high is None:
            return False
        return value < low or value > high

    def evaluate_machine_health(self, machine_id):
        alerts = self.machine_alerts[machine_id]
        print(f"Avaliando a saúde de {machine_id}: {alerts}")

        total_alerts = len(alerts)
        critical_alerts = len([a for a in alerts if a[1] in ["coolant_temp", "oil_pressure"]])
        
        if critical_alerts >= 3:
            self.send_alert(machine_id, "CRITICAL", f"Critical condition: {critical_alerts} critical alerts in last 2 minutes")
        elif total_alerts >= 5:
            self.send_alert(machine_id, "WARNING", f"Warning: {total_alerts} alerts in last 2 minutes")

    def send_alert(self, machine_id, severity, message):
        alert_msg = {
            "machine_id": machine_id,
            "severity": severity,
            "message": message,
            "timestamp": time.time(),
            "action": "stop" if severity == "CRITICAL" else "warn"
        }
        
        try:
            self.sock.sendto(json.dumps(alert_msg).encode(), (UDP_IP, UDP_PORT))
            print(f"Sent {severity} alert for {machine_id}: {message}")
        except Exception as e:
            print(f"Failed to send UDP alert: {e}")

if __name__ == "__main__":
    manager = AlertManager()
    client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = manager.on_connect
    client.on_message = manager.on_message
    client.connect(BROKER, PORT)
    client.loop_forever()