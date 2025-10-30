import paho.mqtt.client as mqtt
import socket
import json
import time
from datetime import datetime, timezone
from influxdb_client_3 import InfluxDBClient3, Point

# Configurações
GROUP_ID = "21"
MQTT_BROKER = "10.6.1.9"
MQTT_PORT = 1883
UDP_IP = "127.0.0.1"
UDP_PORT = 5000

# Configuração do InfluxDB
INFLUX_HOST = "https://eu-central-1-1.aws.cloud2.influxdata.com"
INFLUX_TOKEN = "UKEQ1anxy7Vue4WcDCIH5YC67IbUY3mqXrVFRSiW3i-eA98lF5AeiRADfsAeRKzFUe1-CB0CFF8QFWvj56Vfdg=="
INFLUX_DATABASE = "SRSA"
INFLUX_ORG = "SRSA"

# Tópicos MQTT
TOPIC_MACHINE_UP = f"v3/{GROUP_ID}@ttn/devices/+/up"
TOPIC_INTERNAL_COMMANDS = f"{GROUP_ID}/internal/commands"
TOPIC_DOWN_ACTUATOR = f"v3/{GROUP_ID}@ttn/devices/+/down/push_actuator"
TOPIC_DOWN_ALERT = f"v3/{GROUP_ID}@ttn/devices/+/down/push_alert"

# Inicialização do cliente MQTT
client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)

# Inicialização do socket UDP
udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_sock.bind((UDP_IP, UDP_PORT))
udp_sock.settimeout(0.1)

# Variável global para o cliente InfluxDB
write_client = None
def send_alert_to_influxdb(machine_id, severity, message):
    point = (
        Point("machine_alerts")
        .tag("machine_id", machine_id)
        .field("severity", severity)
        .field("message", message)
        .time(datetime.now(timezone.utc))
    )
    write_client.write(point)

def standardize_units(machine_id, data):
    try:
        # Converter temperatura para °C se estiver em °F
        if machine_id in ["M5", "M6", "M7", "M8"]:  # Máquinas com °F
            data["coolant_temp"] = (data["coolant_temp"] - 32) * 5/9
        
        # Converter pressão de óleo para bar se estiver em psi
        if machine_id in ["M1", "M3", "M5", "M7"]:  # Máquinas com psi
            data["oil_pressure"] = data["oil_pressure"] * 0.0689476
        
        # Converter bateria para V se estiver em mV
        if machine_id == "M8":
            data["battery_potential"] = data["battery_potential"] / 1000
        
        # Converter consumo para l/h se estiver em gal/h
        if machine_id in ["M2", "M3", "M5", "M8"]:  # Máquinas com gal/h
            data["consumption"] = data["consumption"] * 3.78541
        
        return data
    except Exception as e:
        print(f"Erro a standerizar unidades: {e}")
        return data
    
def init_influx_client():
    global write_client
    try:
        write_client = InfluxDBClient3(
            host=INFLUX_HOST,
            token=INFLUX_TOKEN,
            database=INFLUX_DATABASE,
            org=INFLUX_ORG,
            verify_ssl=False
        )
        print("Conexão com InfluxDB estabelecida com sucesso!")
        return True
    except Exception as e:
        print(f"Erro ao conectar ao InfluxDB: {str(e)}")
        write_client = None
        return False

def on_connect(client, userdata, flags, reason_code, properties):
    """Callback para conexão MQTT estabelecida"""
    if reason_code == 0:
        print(f"Conectado ao broker MQTT com sucesso! (flags: {flags})")
        client.subscribe(TOPIC_MACHINE_UP)
        client.subscribe(TOPIC_INTERNAL_COMMANDS)
    else:
        print(f"Falha na conexão. Código: {reason_code}, Propriedades: {properties}")

def on_message(client, userdata, msg):
    try:
        print(f"\n Mensagem recebida no tópico: {msg.topic}")
        payload = json.loads(msg.payload.decode())
        
        if "uplink_message" in payload:
            process_machine_data(payload)
        elif msg.topic == TOPIC_INTERNAL_COMMANDS and isinstance(payload, dict):
            if "action" in payload:
                send_command_to_machine(payload)
            else:
                print(f"Dados recebidos: {json.dumps(payload, indent=2)}")
    except json.JSONDecodeError as e:
        print(f"Erro ao decodificar JSON: {str(e)}")
    except Exception as e:
        print(f"Erro ao processar mensagem: {str(e)}")

def process_machine_data(data):
    """Processa dados da máquina e envia para InfluxDB"""
    try:
        print(f"\n🔧 Processando dados da máquina...")
        
        if "end_device_ids" not in data or "machine_id" not in data["end_device_ids"]:
            print("Estrutura de dados inválida - falta machine_id")
            return
            
        device_id = data["end_device_ids"]["machine_id"]
        
        if "uplink_message" not in data or "decoded_payload" not in data["uplink_message"]:
            print(f"Estrutura de dados inválida para máquina {device_id}")
            return
            
        payload = data["uplink_message"]["decoded_payload"]
        metadata = data["uplink_message"]["rx_metadata"][0]

        standardized_data = {
            "machine_id": device_id,
            "rpm": payload["rpm"],
            "oil_pressure": payload["oil_pressure"],
            "coolant_temp": payload["coolant_temperature"],
            "battery_potential": payload["battery_potential"],
            "consumption": payload["consumption"],
            "rssi": metadata.get("rssi", -100),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        # Padroniza unidades antes de enviar
        standardized_data = standardize_units(device_id, standardized_data)
        
        print(f"Dados padronizados para {device_id}:\n{json.dumps(standardized_data, indent=2)}")
        
        if send_to_influxdb(device_id, standardized_data):
            command_data = {
                "machine_id": device_id,
                "rpm": standardized_data["rpm"],
                "oil_pressure": standardized_data["oil_pressure"],
                "coolant_temp": standardized_data["coolant_temp"],
                "battery_potential": standardized_data["battery_potential"],
                "consumption": standardized_data["consumption"]
            }
            client.publish(TOPIC_INTERNAL_COMMANDS, json.dumps(command_data))
            print(f"📤 Dados enviados para Machine Data Manager")
            
        print(f"Processamento concluído para máquina {device_id}")
        
    except KeyError as e:
        print(f"Campo em falta nos dados da máquina: {str(e)}")
    except Exception as e:
        print(f"Erro ao processar dados da máquina: {str(e)}")

def send_to_influxdb(machine_id, data):
    global write_client
    
    if write_client is None:
        print("Cliente InfluxDB não inicializado. Tentando conectar...")
        if not init_influx_client():
            return False

    try:
        point = (
            Point("machine_metrics")
            .tag("machine_id", machine_id)
            .field("rpm", float(data["rpm"]))
            .field("oil_pressure", float(data["oil_pressure"]))
            .field("coolant_temp", float(data["coolant_temp"]))
            .field("battery_potential", float(data["battery_potential"]))
            .field("consumption", float(data["consumption"]))
            .field("rssi", float(data.get("rssi", -100)))
            .time(datetime.now(timezone.utc))
        )
        
        write_client.write(point)
        print(f"Dados enviados com sucesso para InfluxDB - Máquina: {machine_id}")
        return True
    except Exception as e:
        print(f"Falha ao enviar para InfluxDB: {str(e)}")
        write_client = None
        return False

def send_command_to_machine(command):
    """Envia comandos para a máquina via MQTT"""
    try:
        machine_id = command["machine_id"]
        if command["action"] == "adjust":
            byte_cmd = [0x01, 0x01, 0x01, command["value"] & 0xFF]
            topic = TOPIC_DOWN_ACTUATOR.replace("+", machine_id)
            payload = {
                "downlinks": [{
                    "frm_payload": " ".join([f"0x{b:02X}" for b in byte_cmd]),
                    "f_port": 10,
                    "priority": "NORMAL"
                }]
            }
            client.publish(topic, json.dumps(payload))
            print(f"Comando enviado para {machine_id}")
    except KeyError as e:
        print(f"Campo faltando no comando: {str(e)}")
    except Exception as e:
        print(f"Erro ao enviar comando: {str(e)}")

def check_udp_alerts():
    try:
        data, addr = udp_sock.recvfrom(1024)
        alert = json.loads(data.decode())
        machine_id = alert["machine_id"]
        byte_cmd = [0x02, 0x01, 0x01]
        topic = TOPIC_DOWN_ALERT.replace("+", machine_id)
        payload = {
            "downlinks": [{
                "frm_payload": " ".join([f"0x{b:02X}" for b in byte_cmd]),
                "f_port": 10,
                "priority": "NORMAL"
            }]
        }
        client.publish(topic, json.dumps(payload))
        print(f"ALERTA CRÍTICO enviado para {machine_id}")
    except socket.timeout:
        pass
    except json.JSONDecodeError as e:
        print(f"Erro ao decodificar alerta UDP: {str(e)}")
    except Exception as e:
        print(f"Erro no processamento UDP: {str(e)}")

if __name__ == "__main__":
    print("\n" + "="*50)
    print("Iniciando Data Manager Agent")
    print("="*50 + "\n")
    
    print("🔌 Conectando ao InfluxDB...")
    if not init_influx_client():
        print("\nFalha crítica: não foi possível conectar ao InfluxDB")
        print("Por favor verifique:")
        print(f"- Host: {INFLUX_HOST}")
        print(f"- Token: {INFLUX_TOKEN[:5]}...{INFLUX_TOKEN[-5:]}")
        print(f"- Org: {INFLUX_ORG}")
        print(f"- Database: {INFLUX_DATABASE}")
        exit(1)
    
    # Configura callbacks MQTT
    client.on_connect = on_connect
    client.on_message = on_message
    
    # Conecta ao broker MQTT
    print("\n🔌 Conectando ao broker MQTT...")
    client.connect(MQTT_BROKER, MQTT_PORT)
    client.loop_start()

    print(f"\n🔊 Agent iniciado. Escutando UDP em {UDP_IP}:{UDP_PORT}...")
    print("Aguardando dados...\n")
    
    try:
        last_check = 0
        while True:
            check_udp_alerts()
            
            # Verifica conexão a cada 10 segundos
            current_time = time.time()
            if current_time - last_check > 10:
                if write_client is None:
                    print("Cliente InfluxDB desconectado. Tentando reconectar...")
                    init_influx_client()
                last_check = current_time
                
    except KeyboardInterrupt:
        print("\n Recebido sinal de interrupção. Encerrando...")
        udp_sock.close()
        client.disconnect()
        if write_client:
            write_client.close()
        print("Agent encerrado com sucesso.")