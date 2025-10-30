#ativar/desativar alarme - Controller Console

import paho.mqtt.client as mqtt

GROUP_ID = "01"  
BROKER = "10.6.1.9"
TOPIC_CONTROLLER = f"machine_{GROUP_ID}/controller" #enunciado

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.connect(BROKER)

print("Digite on se quiser ligar o alarme ou off se quiser desligar")

try:
    while True:
        cmd = input("> ").strip().lower()
        if cmd in ["on", "off"]:
            client.publish(TOPIC_CONTROLLER, cmd)
            print(f"Comando '{cmd}' enviado!")
        else:
            print("Comando inválido. Use on ou off")

except KeyboardInterrupt:
    client.disconnect()

