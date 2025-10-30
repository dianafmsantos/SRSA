import paho.mqtt.client as mqtt
import json

# ======= MQTT Info ====== #
GROUP_ID = "01"
BROKER = "10.6.1.9"

PORT = 1883
TOPIC_COOLANT = f"machine_{GROUP_ID}/coolant"
TOPIC_PRESSURE = f"machine_{GROUP_ID}/pressure"
TOPIC_RPM = f"machine_{GROUP_ID}/rpm"
# ========================= #

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Monitor conectado ao broker MQTT!")
        client.subscribe([(TOPIC_COOLANT, 0), (TOPIC_PRESSURE, 0), (TOPIC_RPM, 0)])
    else:
        print(f"Falha na conexão. Código: {reason_code}")

def on_message(client, userdata, msg):
    topic = msg.topic
    payload = msg.payload.decode()

    try:
        data = json.loads(payload)
        # Se o data for número direto, usa-o
        if isinstance(data, int) or isinstance(data, float):
            value = data
        else:
            value = data["value"]

        if topic == TOPIC_COOLANT:
            print(f"Coolant Temperature: {value:.2f} ºC")
        elif topic == TOPIC_PRESSURE:
            print(f"Oil Pressure: {value:.2f} bar")
        elif topic == TOPIC_RPM:
            print(f"RPM: {value:.2f} rpm")
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        print(f"Mensagem mal formada recebida: {payload} ({e})")


client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)

client.loop_forever()
