import serial, time, json
from random import randint, uniform, choice

class SerialReader:
    """
    SerialReader.stream() yields dicts with BMS/vehicle info.
    If serial port can't be opened and simulate_if_fail==True, yields simulated data.
    """

    def __init__(self, port="COM6", baudrate=9600, simulate_if_fail=True):
        self.port = port
        self.baudrate = baudrate
        self.simulate = simulate_if_fail
        self.ser = None
        try:
            self.ser = serial.Serial(self.port, self.baudrate, timeout=1)
            time.sleep(2)
            print(f"[SerialReader] Connected to {self.port} at {self.baudrate}")
        except Exception as e:
            print(f"[SerialReader] Could not open serial port {self.port}: {e}")
            self.ser = None
            if not self.simulate:
                raise

    def parse_line(self, line):
        # Accept either comma-separated tokens or JSON
        line = line.strip()
        if not line:
            return None
        # try json
        try:
            data = json.loads(line)
            return data
        except:
            pass
        # try CSV format: vehicle_id,SOC,SOH,voltage,current,priority
        parts = line.split(",")
        try:
            if len(parts) >= 6:
                return {
                    "vehicle_id": parts[0],
                    "SOC": int(parts[1]),
                    "SOH": int(parts[2]),
                    "voltage": float(parts[3]),
                    "current": float(parts[4]),
                    "priority": parts[5]
                }
        except:
            return None
        return None

    def simulated_data(self):
        vid = f"SIM{randint(1,99)}"
        soc = randint(5, 95)
        soh = randint(80, 100)
        voltage = round(uniform(300, 420), 2)
        current = round(uniform(0, 50), 2)
        priority = choice(["LOW", "MEDIUM", "HIGH"])
        return {
            "vehicle_id": vid,
            "SOC": soc,
            "SOH": soh,
            "voltage": voltage,
            "current": current,
            "priority": priority
        }

    def stream(self):
        # Infinite generator
        while True:
            if self.ser:
                try:
                    raw = self.ser.readline().decode('utf-8', errors='ignore').strip()
                    d = self.parse_line(raw)
                    if d:
                        yield d
                        continue
                    # if parse failed, continue
                except Exception as e:
                    print(f"[SerialReader] read error: {e}")
                    self.ser = None
                    if not self.simulate:
                        break
            # fallback to simulated data
            if self.simulate:
                yield self.simulated_data()
                time.sleep(1)
            else:
                time.sleep(1)
