import paho.mqtt.client as mqtt
from datetime import datetime

GROUP_ID = "21"
BROKER = "10.6.1.9"
PORT = 1883

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Debugger connected!")
        client.subscribe("#")  # Subscreve a todos os tópicos
    else:
        print(f"Connection failed with code {reason_code}")

def on_message(client, userdata, msg):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}]:[{msg.topic}]:{msg.payload.decode()}")

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)
client.loop_forever()