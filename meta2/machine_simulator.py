import paho.mqtt.client as mqtt
import random
import time
import json
from datetime import datetime
import sys

GROUP_ID = "21"  
MACHINE_ID = sys.argv[1]  # Pode ser M1 a M8
UPDATE_TIME = 5 

# Mapeamento das máquinas (ID -> Código e unidades)
MACHINE_SPECS = {
    "M1": {"code": "A23X", "oil_unit": "psi", "temp_unit": "°C", "battery_unit": "V", "consumption_unit": "l/h"},
    "M2": {"code": "B47Y", "oil_unit": "bar", "temp_unit": "°C", "battery_unit": "V", "consumption_unit": "gal/h"},
    "M3": {"code": "C89Z", "oil_unit": "psi", "temp_unit": "°C", "battery_unit": "V", "consumption_unit": "gal/h"},
    "M4": {"code": "D56W", "oil_unit": "bar", "temp_unit": "°C", "battery_unit": "V", "consumption_unit": "l/h"},
    "M5": {"code": "E34V", "oil_unit": "psi", "temp_unit": "°F", "battery_unit": "V", "consumption_unit": "gal/h"},
    "M6": {"code": "F78T", "oil_unit": "bar", "temp_unit": "°F", "battery_unit": "V", "consumption_unit": "l/h"},
    "M7": {"code": "G92Q", "oil_unit": "psi", "temp_unit": "°F", "battery_unit": "V", "consumption_unit": "l/h"},
    "M8": {"code": "H65P", "oil_unit": "bar", "temp_unit": "°F", "battery_unit": "mV", "consumption_unit": "gal/h"},
}

rpm = 1100
coolant_temp = 90.0 if MACHINE_SPECS[MACHINE_ID]["temp_unit"] == "°C" else 194.0  # 90°C = 194°F
oil_pressure = 3.0
battery_potential = 12.6 if MACHINE_SPECS[MACHINE_ID]["battery_unit"] == "V" else 12600  # 12.6V = 12600mV
consumption = 15.0

BROKER = "10.6.1.9"
PORT = 1883
TOPIC_UP = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/up"
TOPIC_ACTUATOR = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/down/push_actuator"
TOPIC_ALERT = f"v3/{GROUP_ID}@ttn/devices/{MACHINE_ID}/down/push_alert"

def on_message(client, userdata, msg):
    if "push_actuator" in msg.topic:
        process_actuator_command(msg.payload)
    elif "push_alert" in msg.topic:
        process_alert_command(msg.payload)


def process_actuator_command(payload):
    try:
        data = json.loads(payload)
        for downlink in data.get("downlinks", []):
            hex_cmd = downlink["frm_payload"].split()
            if len(hex_cmd) >= 4:
                cmd_type = int(hex_cmd[0], 16)
                if cmd_type == 0x01:  
                    action = int(hex_cmd[1], 16)
                    param = int(hex_cmd[2], 16)
                    value = int(hex_cmd[3], 16) if int(hex_cmd[3], 16) <= 127 else -(256 - int(hex_cmd[3], 16))
                    
                    global rpm, coolant_temp, oil_pressure, battery_potential, consumption
                    
                    if param == 0x01: 
                        rpm = max(800, min(3000, rpm + value))
                    elif param == 0x02: 
                        consumption = max(1, min(50, consumption + value))
                    elif param == 0x03: 
                        coolant_temp = max(70 if MACHINE_SPECS[MACHINE_ID]["temp_unit"] == "°C" else 158, 
                                        min(130 if MACHINE_SPECS[MACHINE_ID]["temp_unit"] == "°C" else 266, 
                                        coolant_temp + value))
    except Exception as e:
        print(f"Error processing actuator command: {e}")

def process_alert_command(payload):
    try:
        data = json.loads(payload)
        for downlink in data.get("downlinks", []):
            hex_cmd = downlink["frm_payload"].split()
            if len(hex_cmd) >= 3 and int(hex_cmd[0], 16) == 0x02: 
                action = int(hex_cmd[1], 16)
                reason = int(hex_cmd[2], 16)
                
                if action == 0x01:  # Stop machine
                    print(f"CRITICAL ALERT: Machine {MACHINE_ID} stopping!")
                    global rpm, consumption
                    rpm = 0
                    consumption = 0
    except Exception as e:
        print(f"Error processing alert command: {e}")

def generate_machine_data():
    global rpm, coolant_temp, oil_pressure, battery_potential, consumption
  
    rpm += random.uniform(-50, 200)
    rpm = max(800, min(3000, rpm))
    
    coolant_temp += random.uniform(-0.3, 1.0)
    if MACHINE_SPECS[MACHINE_ID]["temp_unit"] == "°C":
        coolant_temp = max(70.0, min(130.0, coolant_temp))
    else:
        coolant_temp = max(158.0, min(266.0, coolant_temp))  # 70°C = 158°F, 130°C = 266°F
    
    oil_pressure += random.uniform(-0.1, 0.5)
    oil_pressure = max(1.5, min(8.0, oil_pressure))
    
    battery_potential += random.uniform(-0.1, 0.2) if MACHINE_SPECS[MACHINE_ID]["battery_unit"] == "V" else random.uniform(-100, 200)
    if MACHINE_SPECS[MACHINE_ID]["battery_unit"] == "V":
        battery_potential = max(10.0, min(14.0, battery_potential))
    else:
        battery_potential = max(10000, min(14000, battery_potential))  # 10V = 10000mV, 14V = 14000mV
    
    consumption += random.uniform(-1, 1)
    consumption = max(1, min(50, consumption))

    rssi = random.uniform(-120, -50)
    snr = random.uniform(-20, 10)
    channel_rssi = random.uniform(-120, -50)
    
    return {
        "end_device_ids": {
            "machine_id": MACHINE_ID,
            "application_id": "my-application",
            "dev_eui": "70B3D57ED00347C5",
            "join_eui": "0000000000000000",
            "dev_addr": "260B1234"
        },
        "received_at": datetime.utcnow().isoformat() + "Z",
        "uplink_message": {
            "f_port": 1,
            "f_cnt": random.randint(1000, 2000),
            "frm_payload": "BASE64_ENCODED_PAYLOAD",
            "decoded_payload": {
                "rpm": rpm,
                "coolant_temperature": coolant_temp,
                "oil_pressure": oil_pressure,
                "battery_potential": battery_potential,
                "consumption": consumption,
                "machine_type": MACHINE_SPECS[MACHINE_ID]["code"]
            },
            "rx_metadata": [{
                "gateway_id": "gateway-1",
                "rssi": rssi,
                "snr": snr,
                "channel_rssi": channel_rssi,
                "uplink_token": "TOKEN_VALUE"
            }],
            "settings": {
                "data_rate": {
                    "modulation": "LORA",
                    "bandwidth": 125000,
                    "spreading_factor": 7
                },
                "frequency": "868300000",
                "timestamp": int(time.time())
            },
            "consumed_airtime": "0.061696s"
        }
    }

client = mqtt.Client(callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
client.connect(BROKER, PORT)
client.loop_start()
client.on_message = on_message
client.subscribe(TOPIC_ACTUATOR)
client.subscribe(TOPIC_ALERT)

try:
    while True:
        machine_data = generate_machine_data()
        client.publish(TOPIC_UP, json.dumps(machine_data))
        print(f"Published data to {TOPIC_UP}")
        time.sleep(UPDATE_TIME)
except KeyboardInterrupt:
    client.disconnect()