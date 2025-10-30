#Publisher - Machine Sensors

import paho.mqtt.client as mqtt
import random
import time
import json

GROUP_ID = "01"
BROKER = "10.6.1.9"

PORT = 1883

# Tópicos MQTT - enunciado
TOPIC_COOLANT = f"machine_{GROUP_ID}/coolant"
TOPIC_PRESSURE = f"machine_{GROUP_ID}/pressure"
TOPIC_RPM = f"machine_{GROUP_ID}/rpm"

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        print("Conectado ao broker MQTT!")
    else:
        print(f"Falha na conexão. Código: {reason_code}")

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.connect(BROKER, PORT)
client.loop_start()

try:
    while True:
        #Valores da tabela 1
        temperature = random.uniform(10, 200)  
        oil_pressure = random.uniform(0, 8)     
        rotations_per_minute = random.uniform(0, 4000)           

        client.publish(TOPIC_COOLANT, json.dumps({"value": temperature}))
        client.publish(TOPIC_PRESSURE, json.dumps({"value": oil_pressure}))
        client.publish(TOPIC_RPM, json.dumps({"value": rotations_per_minute}))

        print(f"Publicado: Temp={temperature:.1f}ºC, Pressão={oil_pressure:.1f}bar, RPM={rotations_per_minute :.1f}")
        time.sleep(2) 

except KeyboardInterrupt:
    print("Fechar publisher...")
    client.disconnect()