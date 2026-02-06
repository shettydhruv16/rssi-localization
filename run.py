import paho.mqtt.client as mqtt
import joblib
import pandas as pd
import time
import numpy as np

# --- CONFIG ---
BROKER = "127.0.0.1"
TOPIC_R1 = "home/room1"
TOPIC_R2 = "home/room2"
TARGET_MACS = ["aa:ce:0d:10:62:1b", "76:43:a8:1d:2b:ce"]
NODES = ["node1", "node2", "node3"]

# Detection Settings
CONFIDENCE_THRESHOLD = 0.65 

# Load the AI components
try:
    model = joblib.load("brain.pkl")
    scaler = joblib.load("scaler.pkl")
    print("✅ KNN Brain & Scaler Loaded!")
except Exception as e:
    print(f"❌ Error: {e}")
    exit()

# This is our "Bucket" (Buffer) for windowing
window_buffer = {node: [] for node in NODES}

def on_message(client, userdata, msg):
    try:
        parts = msg.payload.decode().split(',')
        node_id = parts[0].strip().lower()
        mac = parts[1].strip().lower()
        rssi = int(parts[2])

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

print("--- 🧠 KNN AGGREGATE CONTROLLER STARTING ---")

current_room_state = None

while True:
    # 1. AGGREGATE DATA (The 1-Second Window)
    processed_features = {}
    
    for node in NODES:
        signals = window_buffer[node]
        
        if len(signals) > 0:
            max_rssi = max(signals)
            avg_rssi = int(np.mean(signals))
            count = len(set(signals)) # Number of unique signals seen
        else:
            # Silence: No target devices found in this 1s window
            max_rssi, avg_rssi, count = -100, -100, 0
        
        processed_features[f"{node}_max"] = max_rssi
        processed_features[f"{node}_avg"] = avg_rssi
        processed_features[f"{node}_count"] = count
        
        # CLEAR THE BUCKET for the next second
        window_buffer[node] = []

    # 2. PREPARE INPUT FOR MODEL
    # Ensure column order matches train.py EXACTLY
    input_df = pd.DataFrame([processed_features])[[
        "node1_max", "node1_avg", "node1_count",
        "node2_max", "node2_avg", "node2_count",
        "node3_max", "node3_avg", "node3_count"
    ]]

    # 3. SCALE & PREDICT
    try:
        input_scaled = scaler.transform(input_df)
        probs = model.predict_proba(input_scaled)[0]
        max_conf = max(probs)
        predicted_state = model.classes_[probs.argmax()]

        # 4. MULTI-ROOM LIGHTING LOGIC
        if max_conf >= CONFIDENCE_THRESHOLD:
            if predicted_state != current_room_state:
                print(f"📍 State Change: {predicted_state} ({max_conf*100:.1f}%)")
                
                # Logic to handle strings like 'RoomA_RoomB'
                # Room 1 Logic
                if "RoomA" in predicted_state:
                    client.publish(TOPIC_R1, "ON")
                else:
                    client.publish(TOPIC_R1, "OFF")

                # Room 2 Logic
                if "RoomB" in predicted_state:
                    client.publish(TOPIC_R2, "ON")
                else:
                    client.publish(TOPIC_R2, "OFF")
                
                current_room_state = predicted_state

        # Debug Print
        print(f"Current State: {predicted_state} | Conf: {max_conf:.2f}", end='\r')

    except Exception as e:
        print(f"\n⚠️ Prediction Error: {e}")

    time.sleep(1.0) # Wait 1 second to gather more data for the next window