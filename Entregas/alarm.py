import paho.mqtt.client as mqtt
from gpiozero import LED, Buzzer
import time
import json
import threading

# ======= Configuração dos GPIO PIN's ====== #
green_led = LED(20) 
yellow_led = LED(6) 
red_led = LED(18)
buzzer = Buzzer(22)
# =========================================== #

# ======= Configuração MQTT ====== #
GROUP_ID = "01"  
BROKER = "10.6.1.9"     
PORT = 1883

# Tópicos MQTT para subscrição
TOPIC_COOLANT = f"machine_{GROUP_ID}/coolant"
TOPIC_PRESSURE = f"machine_{GROUP_ID}/pressure"
TOPIC_RPM = f"machine_{GROUP_ID}/rpm"
TOPIC_CONTROLLER = f"machine_{GROUP_ID}/controller"
# ================================= #

# ======= Estado Atual da Máquina ====== #
status = {
    "active": False,
    "coolant": None,
    "pressure": None,
    "rpm": None,
    "last_update": time.time()
}
# ======================================= #

def avaliar_estado():
    """Controla os LEDs e o buzzer conforme o estado da máquina."""
    if not status["active"]:
        apagar_tudo()
        return

    coolant = status["coolant"]
    pressure = status["pressure"]
    rpm = status["rpm"]

    # Verificar se já recebemos dados de todos os sensores
    if None in [coolant, pressure, rpm]:
        print("À espera de dados dos sensores...")
        apagar_tudo()
        return

    # Definir limites saudáveis
    temp_healthy = 90 <= coolant <= 105
    pressure_healthy = 1 <= pressure <= 5
    rpm_ok = rpm <= 2500

    # Controlar o buzzer
    if rpm_ok:
        buzzer.off()
    else:
        buzzer.on()

    # Controlar os LEDs
    if temp_healthy and pressure_healthy:
        green_led.on()
        yellow_led.off()
        red_led.off()
        print("Status: OK (LED Verde Ligado)")
    elif not temp_healthy and not pressure_healthy:
        green_led.off()
        yellow_led.off()
        red_led.on()
        print("Status: PERIGO (LED Vermelho Ligado)")
    else:
        green_led.off()
        yellow_led.on()
        red_led.off()
        print("Status: PROBLEMA (LED Amarelo Ligado)")

def apagar_tudo():
    """Desliga todos os LEDs e o buzzer."""
    green_led.off()
    yellow_led.off()
    red_led.off()
    buzzer.off()

def flash_red_led():
    """Piscar o LED vermelho e ativar buzzer quando sensores falham."""
    red_led.blink(on_time=0.5, off_time=0.5)
    buzzer.on()

def check_sensor_timeout():
    """Verifica se pararam de chegar dados dos sensores."""
    while True:
        if time.time() - status["last_update"] > 5:
            print("Sensores Desconectados!")
            flash_red_led()
        time.sleep(2)

# === Handlers do Cliente MQTT === #

def on_connect(client, userdata, flags, reason_code, properties):
    """Função chamada quando o cliente se conecta ao broker."""
    if reason_code == 0:
        print("Conectado ao broker MQTT!")
        client.subscribe([
            (TOPIC_COOLANT, 0),
            (TOPIC_PRESSURE, 0),
            (TOPIC_RPM, 0),
            (TOPIC_CONTROLLER, 0)
        ])
    else:
        print(f"Falha na conexão. Código: {reason_code}")

def on_message(client, userdata, msg):
    """Função chamada ao receber mensagens dos tópicos subscritos."""
    topic = msg.topic
    payload = msg.payload.decode()

    if topic == TOPIC_CONTROLLER:
        status["active"] = payload.lower() == "on"
        print(f"Alarme {'ATIVADO' if status['active'] else 'DESATIVADO'}")
    else:
        try:
            data = json.loads(payload)
            value = data["value"]
            if topic == TOPIC_COOLANT:
                status["coolant"] = value
            elif topic == TOPIC_PRESSURE:
                status["pressure"] = value
            elif topic == TOPIC_RPM:
                status["rpm"] = value
            status["last_update"] = time.time()  # Atualiza o timestamp
        except (json.JSONDecodeError, KeyError):
            print(f"Erro a interpretar payload: {payload}")

    avaliar_estado()

# === Inicialização do Cliente MQTT === #

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT)
client.loop_start()

# === Monitorização em paralelo para timeout de sensores === #

sensor_check_thread = threading.Thread(target=check_sensor_timeout)
sensor_check_thread.daemon = True
sensor_check_thread.start()

# === Loop Principal === #

try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    print("A desligar sistema...")
    apagar_tudo()
    client.disconnect()
