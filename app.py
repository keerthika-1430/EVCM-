from flask import Flask, render_template, jsonify, request
import threading, time
from serial_reader import SerialReader

app = Flask(__name__)

# ---------------- Config ----------------
SERIAL_PORT = "COM6"     # <<-- change to your Proteus virtual COM (e.g., COM5/COM6)
BAUD_RATE = 9600
READ_SIMULATED_IF_NO_SERIAL = True

# --------------- Shared State -------------
bms_latest = {"vehicle_id": "SIM", "SOC": 20, "SOH": 100, "voltage": 360.0, "current": 0.0, "priority": "LOW", "timestamp": time.time()}

# 3 charging slots (you can expand)
slots = [
    {"id": 1, "occupied": False, "vehicle_id": None, "time": 0, "cost": 0.0, "charging_type": None},
    {"id": 2, "occupied": False, "vehicle_id": None, "time": 0, "cost": 0.0, "charging_type": None},
    {"id": 3, "occupied": False, "vehicle_id": None, "time": 0, "cost": 0.0, "charging_type": None},
]

vehicles_queue = []  # incoming vehicles from serial (append-only)

# ---------------- Utilities ----------------
def now_ts():
    return int(time.time())

def calculate_time_minutes(soc, charging_type):
    # Example: fast charges ~2% per minute, slow ~1% per minute
    soc = int(soc)
    remaining = max(0, 100 - soc)
    if charging_type == "fast":
        return int(remaining / 2)  # minutes
    return int(remaining / 1)      # minutes

def calculate_cost(soc, charging_type):
    # cost per % charged (simple model) in ₹
    soc = int(soc)
    remaining = max(0, 100 - soc)
    rate_per_percent = 0.5 if charging_type == "slow" else 0.85
    return round(remaining * rate_per_percent, 2)

# ---------------- AI Recommendation ----------------
def ai_recommendation(current_soc):
    if current_soc is None or current_soc == "":
        current_soc = 0
    current_soc = int(current_soc)
    rec = {}
    rec["charging_speed"] = "fast" if current_soc < 50 else "slow"

    free_slots = [s for s in slots if not s["occupied"]]
    if free_slots:
        rec["next_free_slot"] = free_slots[0]["id"]
    else:
        # slot which finishes soonest
        rec["next_free_slot"] = min(slots, key=lambda s: s["time"])["id"]

    rec["estimated_time_min"] = calculate_time_minutes(current_soc, rec["charging_speed"])
    rec["estimated_cost"] = calculate_cost(current_soc, rec["charging_speed"])
    return rec

# ---------------- Slot Allocation ----------------
def allocate_first_free(vehicle_id, charging_type, soc):
    for slot in slots:
        if not slot["occupied"]:
            slot["occupied"] = True
            slot["vehicle_id"] = vehicle_id
            slot["charging_type"] = charging_type
            slot["time"] = calculate_time_minutes(soc, charging_type)  # minutes
            slot["cost"] = calculate_cost(soc, charging_type)
            return slot
    return None

# ---------------- Serial Reader Setup ----------------
serial_reader = SerialReader(port=SERIAL_PORT, baudrate=BAUD_RATE, simulate_if_fail=READ_SIMULATED_IF_NO_SERIAL)

def serial_consumer_thread():
    global bms_latest, vehicles_queue
    for data in serial_reader.stream():  # generator yields dicts
        # Expecting data structure: {"vehicle_id":..., "SOC":int, "SOH":int, "voltage":float, "current":float, "priority":str}
        data["timestamp"] = now_ts()
        bms_latest = data
        vehicles_queue.append(data)
        # optionally cap vehicles_queue
        if len(vehicles_queue) > 200:
            vehicles_queue = vehicles_queue[-200:]

# start thread
t = threading.Thread(target=serial_consumer_thread, daemon=True)
t.start()

# --------------- Flask Routes ----------------
@app.route("/")
def index():
    return render_template("index.html", slots=slots, vehicles=list(reversed(vehicles_queue[-10:])))  # show recent 10

@app.route("/api/bms")
def api_bms():
    return jsonify(bms_latest)

@app.route("/api/slots")
def api_slots():
    return jsonify(slots)

@app.route("/api/queue")
def api_queue():
    return jsonify(list(reversed(vehicles_queue[-50:])))  # last 50

@app.route("/api/recommend")
def api_recommend():
    soc = bms_latest.get("SOC", 0)
    return jsonify(ai_recommendation(soc))

@app.route("/api/allocate", methods=["POST"])
def api_allocate():
    body = request.json or {}
    vehicle_id = body.get("vehicle_id") or bms_latest.get("vehicle_id") or f"V{now_ts()}"
    ctype = body.get("charging_type") or "fast"
    soc = body.get("SOC") or bms_latest.get("SOC", 0)
    slot = allocate_first_free(vehicle_id, ctype, soc)
    if slot:
        return jsonify({"status": "success", "slot": slot})
    return jsonify({"status": "failed", "message": "No free slots"}), 400

@app.route("/api/reset", methods=["POST"])
def api_reset():
    for s in slots:
        s.update({"occupied": False, "vehicle_id": None, "time": 0, "cost": 0.0, "charging_type": None})
    return jsonify({"status": "reset_done"})

# ---------------- Run ----------------
if __name__ == "__main__":
    app.run(debug=True)
