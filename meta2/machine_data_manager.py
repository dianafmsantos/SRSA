import paho.mqtt.client as mqtt
import json

GROUP_ID = "21"
BROKER = "10.6.1.9"
PORT = 1883

TOPIC_INTERNAL = f"{GROUP_ID}/internal/data"
TOPIC_CONTROL = f"{GROUP_ID}/control"

def load_healthy_ranges(filepath="intervals.cfg"):
    keys = ["rpm", "coolant_temp", "oil_pressure", "battery_potential", "consumption"]
    healthy_ranges = {}

    try:
        with open(filepath, "r") as file:
            for key, line in zip(keys, file):
                parts = line.split("#")[0].split()
                if len(parts) >= 3:
                    low, high, ideal = map(float, parts)
                    healthy_ranges[key] = {
                        "low": low,
                        "high": high,
                        "ideal": ideal
                    }
    except Exception as e:
        print(f"Erro ao ler o ficheiro de intervalos: {e}")
        exit(1)

    return healthy_ranges

HEALTHY_RANGES = load_healthy_ranges("intervals.cfg")

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Machine Data Manager conectado com sucesso.")
        client.subscribe(TOPIC_INTERNAL)
    else:
        print(f"Falha na ligação ao broker. Código: {reason_code}")

def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode())
        check_parameters(data)
    except Exception as e:
        print(f"Erro ao processar mensagem: {e}")

def check_parameters(data):
    alerts = []

    if data["rpm"] < HEALTHY_RANGES["rpm"]["low"]:
        alerts.append(("rpm", "low"))
    elif data["rpm"] > HEALTHY_RANGES["rpm"]["high"]:
        alerts.append(("rpm", "high"))

    if data["coolant_temp"] > HEALTHY_RANGES["coolant_temp"]["high"]:
        alerts.append(("coolant_temp", "high"))

    if data["oil_pressure"] < HEALTHY_RANGES["oil_pressure"]["low"]:
        alerts.append(("oil_pressure", "low"))
    elif data["oil_pressure"] > HEALTHY_RANGES["oil_pressure"]["high"]:
        alerts.append(("oil_pressure", "high"))

    if data["battery_potential"] < HEALTHY_RANGES["battery_potential"]["low"]:
        alerts.append(("battery_potential", "low"))

    if data["consumption"] > HEALTHY_RANGES["consumption"]["high"]:
        alerts.append(("consumption", "high"))

    if alerts:
        send_control_command(data["machine_id"], alerts)

def send_control_command(machine_id, alerts):
    priority_order = ["coolant_temp", "oil_pressure", "rpm", "battery_potential", "consumption"]
    
    for param in priority_order:
        for alert in alerts:
            if alert[0] == param:
                command = {
                    "machine_id": machine_id,
                    "parameter": param,
                    "action": "decrease" if alert[1] == "high" else "increase",
                    "value": 5 if param in ["coolant_temp", "oil_pressure"] else 2
                }
                client.publish(TOPIC_CONTROL, json.dumps(command))
                return

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)
client.loop_forever()
