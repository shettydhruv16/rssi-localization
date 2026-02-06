import paho.mqtt.client as mqtt
import csv
import time
import os
import numpy as np

# --- CONFIG ---
BROKER = "127.0.0.1"
DATA_FILE = "aggregate_occupancy.csv"
NODES = ["node1", "node2", "node3"]
TARGET_MACS = ["aa:ce:0d:10:62:1b", "76:43:a8:1d:2b:ce"]

# Buffer to hold signals collected during the current 1-second window
window_buffer = {node: [] for node in NODES}

def on_message(client, userdata, msg):
    try:
        # Payload format: "node_id,mac,rssi"
        parts = msg.payload.decode().split(',')
        node_id = parts[0]
        mac = parts[1].strip().lower()
        rssi = int(parts[2])

        # Filter: Only aggregate if it's one of our simulation devices
        if mac in TARGET_MACS and node_id in window_buffer:
            window_buffer[node_id].append(rssi)
    except:
        pass

# MQTT Setup
client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.connect(BROKER, 1883, 60)
client.subscribe("sniffer/data")
client.on_message = on_message
client.loop_start()

# Initialize CSV
if not os.path.exists(DATA_FILE):
    with open(DATA_FILE, 'w', newline='') as f:
        headers = []
        for n in NODES:
            headers.extend([f"{n}_max", f"{n}_avg", f"{n}_count"])
        headers.append("Label")
        csv.writer(f).writerow(headers)

print("--- 📡 AGGREGATE DATA COLLECTOR (MAC-AGNOSTIC) ---")

while True:
    label = input("\nENTER ROOM(S) OCCUPIED (e.g., 'RoomA', 'RoomA_RoomB', 'Empty'): ")
    if label == 'exit': break

    print(f"🔴 Recording state: {label}... (Ctrl+C to stop)")
    
    try:
        while True:
            row = []
            for node in NODES:
                signals = window_buffer[node]
                
                if len(signals) > 0:
                    max_rssi = max(signals)
                    avg_rssi = int(np.mean(signals))
                    count = len(set(signals)) # Number of unique signals as a count proxy
                else:
                    # Silence/No target devices found
                    max_rssi, avg_rssi, count = -100, -100, 0
                
                row.extend([max_rssi, avg_rssi, count])
                window_buffer[node] = [] # Flush for next window

            with open(DATA_FILE, 'a', newline='') as f:
                csv.writer(f).writerow(row + [label])
            
            print(f"Window Captured: {row} -> {label}")
            time.sleep(1.0)
            
    except KeyboardInterrupt:
        print(f"\n⏹️ Stopped recording {label}.")