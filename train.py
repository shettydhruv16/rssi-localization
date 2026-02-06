import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.neighbors import KNeighborsClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score, classification_report

# --- CONFIG ---
DATA_FILE = "aggregate_occupancy.csv" # Ensure this matches collector2.py
MODEL_FILE = "brain.pkl"
SCALER_FILE = "scaler.pkl"

# 1. Load Dataset
print(f"📂 Loading dataset: {DATA_FILE}...")
try:
    df = pd.read_csv(DATA_FILE)
except FileNotFoundError:
    print(f"❌ Error: {DATA_FILE} not found. Did you run collector2.py?")
    exit()

# 2. Define Features and Target
# These must match the headers in your aggregate_occupancy.csv exactly
feature_cols = [
    "node1_max", "node1_avg", "node1_count",
    "node2_max", "node2_avg", "node2_count",
    "node3_max", "node3_avg", "node3_count"
]

X = df[feature_cols]
y = df["Label"]

print(f"📊 Samples loaded: {len(df)}")
print(f"🏷️ Unique labels to learn: {list(y.unique())}")

# 3. Split Data (80% Train, 20% Test)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# 4. Feature Scaling 
# This is vital because 'RSSI' (up to -100) and 'Count' (small integers) 
# are on very different scales.
scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_test_scaled = scaler.transform(X_test)

# 5. Train KNN Model
# We use weights='distance' so that very similar fingerprints have 
# a stronger influence on the result.
print("🧠 Training KNN Model for multi-room states...")
model = KNeighborsClassifier(n_neighbors=5, weights='distance')
model.fit(X_train_scaled, y_train)

# 6. Evaluate
y_pred = model.predict(X_test_scaled)
acc = accuracy_score(y_test, y_pred)

print("-" * 30)
print(f"✅ Training Complete! Accuracy: {acc * 100:.2f}%")
print("-" * 30)
# This shows you which labels the AI is struggling with (e.g. RoomA vs RoomA_RoomB)
print(classification_report(y_test, y_pred))

# 7. Save Model & Scaler
joblib.dump(model, MODEL_FILE)
joblib.dump(scaler, SCALER_FILE)
print(f"💾 Files saved: {MODEL_FILE} and {SCALER_FILE}")