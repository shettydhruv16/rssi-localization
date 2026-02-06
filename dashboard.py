import streamlit as st
import paho.mqtt.client as mqtt
import time
from datetime import datetime

# --- CONFIGURATION ---
BROKER = "127.0.0.1"
TOPIC_R1 = "home/room1"
TOPIC_R2 = "home/room2"

st.set_page_config(page_title="Smart Home Monitor", page_icon="📡", layout="wide")

# --- SHARED STATE ---
class IoTState:
    def __init__(self):
        self.room1 = "OFF"
        self.room2 = "OFF"
        self.last_update = "Waiting for data..."
        self.connected = False
        self.log = [] # Store last 5 messages for debugging

@st.cache_resource
def get_shared_state():
    return IoTState()

shared_state = get_shared_state()

# --- MQTT SETUP ---
@st.cache_resource
def start_mqtt():
    def on_connect(client, userdata, flags, reason_code, properties):
        if reason_code == 0:
            shared_state.connected = True
            client.subscribe([(TOPIC_R1, 0), (TOPIC_R2, 0)])
        else:
            shared_state.connected = False

    def on_message(client, userdata, msg):
        payload = msg.payload.decode()
        timestamp = datetime.now().strftime("%H:%M:%S")
        
        # Update State
        if msg.topic == TOPIC_R1:
            shared_state.room1 = payload
        elif msg.topic == TOPIC_R2:
            shared_state.room2 = payload
        
        shared_state.last_update = timestamp
        
        # Add to debug log
        log_entry = f"[{timestamp}] {msg.topic}: {payload}"
        shared_state.log.insert(0, log_entry)
        if len(shared_state.log) > 5:
            shared_state.log.pop()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    client.on_connect = on_connect
    client.on_message = on_message
    
    try:
        client.connect(BROKER, 1883, 60)
        client.loop_start()
        return client
    except Exception as e:
        return None

mqtt_client = start_mqtt()

# --- UI HEADER ---
st.title("📡 Smart Home Dashboard")

# Connection Status Bar
if mqtt_client is None:
    st.error("❌ CRITICAL ERROR: Could not connect to Mosquitto Broker on 127.0.0.1")
    st.stop()
elif shared_state.connected:
    st.success(f"🟢 Connected to MQTT | Last Update: {shared_state.last_update}")
else:
    st.warning("⚠️ Connecting to Broker... (If this persists, check Mosquitto)")

# --- MAIN CONTROL AREA ---
st.divider()

col1, col2 = st.columns(2)

def render_bulb(label, state):
    # Visual Logic
    is_on = (state == "ON")
    color = "#FFD700" if is_on else "#555"
    glow = "0 0 20px #FFD700" if is_on else "none"
    opacity = "1.0" if is_on else "0.3"
    
    return f"""
    <div style="
        text-align: center; 
        background-color: #222; 
        padding: 20px; 
        border-radius: 10px; 
        border: 2px solid {color};
        box-shadow: {glow};
        margin-bottom: 10px;">
        <h3 style="margin:0; color: #AAA;">{label}</h3>
        <h1 style="font-size: 60px; margin: 10px; opacity: {opacity};">💡</h1>
        <h2 style="margin:0; color: {color};">{state}</h2>
    </div>
    """

with col1:
    st.markdown(render_bulb("LIVING ROOM", shared_state.room1), unsafe_allow_html=True)
    if st.button("Toggle Room 1", use_container_width=True):
        new_val = "OFF" if shared_state.room1 == "ON" else "ON"
        mqtt_client.publish(TOPIC_R1, new_val)

with col2:
    st.markdown(render_bulb("BEDROOM", shared_state.room2), unsafe_allow_html=True)
    if st.button("Toggle Room 2", use_container_width=True):
        new_val = "OFF" if shared_state.room2 == "ON" else "ON"
        mqtt_client.publish(TOPIC_R2, new_val)

# --- DEBUG LOG ---
st.divider()
st.subheader("📝 Live Message Log")
for entry in shared_state.log:
    st.text(entry)

# --- AUTO REFRESH LOGIC ---
# We use a placeholder to count down instead of blocking the whole UI
time.sleep(0.5) 
st.rerun()