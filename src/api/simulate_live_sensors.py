import csv
import time
import random
import sys
import json
from datetime import datetime

# قراءة الإعدادات من argv[1] (كـ JSON)
if len(sys.argv) > 1:
    settings = json.loads(sys.argv[1])
else:
    settings = {}

PLANT = settings.get("plant", "tomato")
CSV_PATH = f"data/raw/{PLANT}_live.csv"
interval = int(settings.get("interval", 60))
tmin = float(settings.get("temperature_min", 22))
tmax = float(settings.get("temperature_max", 32))
hmin = float(settings.get("humidity_min", 40))
hmax = float(settings.get("humidity_max", 80))
phmin = float(settings.get("ph_min", 6.0))
phmax = float(settings.get("ph_max", 7.0))
lmin = float(settings.get("light_min", 300))
lmax = float(settings.get("light_max", 400))

def init_csv():
    try:
        with open(CSV_PATH, "x", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "temperature", "humidity", "ph_level", "light_intensity"])
    except FileExistsError:
        pass

def generate_row(state):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    # ديناميكية واقعية: تغيّر تدريجي حسب الحالة السابقة
    temp = min(max(state["temperature"] + random.uniform(-0.5, 0.5), tmin), tmax)
    hum = min(max(state["humidity"] + random.uniform(-1, 1), hmin), hmax)
    ph = min(max(state["ph_level"] + random.uniform(-0.03, 0.03), phmin), phmax)
    light = min(max(state["light_intensity"] + random.uniform(-4, 4), lmin), lmax)
    # (يمكنك تطوير النموذج ليأخذ في الحسبان أوامر الري/التهوية من ملف أو socket لاحقاً)
    return [now, round(temp,2), round(hum,2), round(ph,2), round(light,2)], {
        "temperature": temp,
        "humidity": hum,
        "ph_level": ph,
        "light_intensity": light
    }

def main():
    init_csv()
    # ابدأ من منتصف الإعدادات
    state = {
        "temperature": (tmin + tmax) / 2,
        "humidity": (hmin + hmax) / 2,
        "ph_level": (phmin + phmax) / 2,
        "light_intensity": (lmin + lmax) / 2
    }
    while True:
        row, state = generate_row(state)
        with open(CSV_PATH, "a", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(row)
        print("تمت إضافة بيانات افتراضية:", row)
        time.sleep(interval)

if __name__ == "__main__":
    main()
