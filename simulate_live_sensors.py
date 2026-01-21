import csv
import time
import random
import os
import sys
import json
import signal
from datetime import datetime

# --- دعم الإيقاف من الباكند ---
stop_flag = False
def signal_handler(sig, frame):
    global stop_flag
    stop_flag = True

signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

# --- قراءة الإعدادات من سطر الأوامر (JSON) ---
if len(sys.argv) >= 2:
    settings = json.loads(sys.argv[1])
else:
    settings = {
        "plant": "tomato",
        "interval": 60,
        "temperature_min": 22,
        "temperature_max": 32,
        "humidity_min": 40,
        "humidity_max": 80,
        "ph_min": 6.0,
        "ph_max": 7.0,
        "light_min": 300,
        "light_max": 400
    }

PLANT = settings["plant"]
INTERVAL = int(settings["interval"])
CSV_PATH = f"data/raw/{PLANT}_sim.csv"

def init_csv():
    os.makedirs(os.path.dirname(CSV_PATH), exist_ok=True)
    if not os.path.exists(CSV_PATH):
        with open(CSV_PATH, "w", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "temperature", "humidity", "ph_level", "light_intensity"])

def generate_row():
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    temperature = round(random.uniform(settings["temperature_min"], settings["temperature_max"]), 2)
    humidity = round(random.uniform(settings["humidity_min"], settings["humidity_max"]), 2)
    ph_level = round(random.uniform(settings["ph_min"], settings["ph_max"]), 2)
    light_intensity = round(random.uniform(settings["light_min"], settings["light_max"]), 2)
    return [now, temperature, humidity, ph_level, light_intensity]

def main():
    init_csv()
    while not stop_flag:
        row = generate_row()
        with open(CSV_PATH, "a", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(row)
        print("تمت إضافة بيانات افتراضية:", row)
        # انتظر الفترة المطلوبة بدقة حتى لو تم تغيير interval إلى قيمة صغيرة
        for _ in range(INTERVAL):
            if stop_flag:
                break
            time.sleep(1)

if __name__ == "__main__":
    main()
