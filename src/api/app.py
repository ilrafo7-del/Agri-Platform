from flask import Flask, request, jsonify
from flask_cors import CORS
import os
from datetime import datetime
import threading
import time

import pandas as pd
import numpy as np
import os
from datetime import datetime, timedelta

experiments = []
BASE_GROWTH_DIR = os.path.abspath("data/clean/growth_indicators")

current_sim_settings = None

import json

EXPERIMENTS_FILE = "experiments.json"
GREENHOUSES_FILE = "greenhouses.json"

def save_experiments():
    with open(EXPERIMENTS_FILE, "w", encoding="utf8") as f:
        json.dump(experiments, f, ensure_ascii=False, indent=2)

def load_experiments():
    global experiments
    try:
        with open(EXPERIMENTS_FILE, encoding="utf8") as f:
            experiments.clear()
            experiments.extend(json.load(f))
    except Exception:
        experiments.clear()

def save_greenhouses():
    with open(GREENHOUSES_FILE, "w", encoding="utf8") as f:
        json.dump(greenhouses, f, ensure_ascii=False, indent=2)

def load_greenhouses():
    global greenhouses
    try:
        with open(GREENHOUSES_FILE, encoding="utf8") as f:
            greenhouses.clear()
            greenhouses.extend(json.load(f))
    except Exception:
        greenhouses.clear()

# --- دالة لجلب إحصائيات القيم الحية خلال نافذة زمنية ---
def get_recent_sensor_stats(plant, window_minutes=15):
    csv_path = f"data/raw/{plant}_live.csv"
    if not os.path.exists(csv_path):
        return None
    df = pd.read_csv(csv_path)
    if "timestamp" not in df.columns:
        # إذا لم يوجد عمود الوقت، اعتبر كل القيم حديثة (للتجربة فقط)
        df["timestamp"] = datetime.now()
    else:
        df["timestamp"] = pd.to_datetime(df["timestamp"], errors='coerce')
        df = df.dropna(subset=["timestamp"])
    now = datetime.now()
    recent = df[df["timestamp"] >= now - timedelta(minutes=window_minutes)]
    if recent.empty:
        return None
    stats = {
        "temperature_mean": recent["temperature"].mean(),
        "humidity_mean": recent["humidity"].mean(),
        "ph_level_mean": recent["ph_level"].mean(),
        "light_intensity_mean": recent["light_intensity"].mean(),
        "temperature_std": recent["temperature"].std(),
        "humidity_std": recent["humidity"].std(),
        "ph_level_std": recent["ph_level"].std(),
        "light_intensity_std": recent["light_intensity"].std(),
        "start_time": recent["timestamp"].min(),
        "end_time": recent["timestamp"].max(),
        "n_samples": len(recent)
    }
    return stats

# --- دالة توقع المرض/الاضطراب من الصورة (نموذج تجريبي) ---
def predict_disease_and_disorder(image_path):
    fname = os.path.basename(image_path).lower()
    if "fungus" in fname or "فطر" in fname:
        return "مرض فطري", 0.95, None
    elif "bacteria" in fname or "بكتيريا" in fname:
        return "مرض بكتيري", 0.92, None
    elif "water" in fname or "dry" in fname or "ماء" in fname:
        return "سليم", 0.7, "نقص ماء"
    elif "light" in fname or "dark" in fname or "ضوء" in fname:
        return "سليم", 0.7, "نقص ضوء"
    elif "fertilizer" in fname or "سماد" in fname:
        return "سليم", 0.7, "نقص سماد"
    elif "heat" in fname or "حرارة" in fname:
        return "سليم", 0.7, "إجهاد حراري"
    elif "healthy" in fname or "سليم" in fname:
        return "سليم", 0.99, None
    else:
        return "سليم", 0.6, None

# --- دالة توقع الظروف المثلى (نموذج تجريبي) ---
def predict_optimal_env(plant):
    # يمكنك هنا تحميل نموذج فعلي لكل نبتة
    return {
        "temperature": 25,
        "humidity": 65,
        "ph_level": 6.5,
        "light_intensity": 350
    }

from flask import request, jsonify
import os, tempfile, shutil
from datetime import datetime

import tensorflow as tf
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications import MobileNetV2, ResNet50, VGG16
from tensorflow.keras.layers import Dense, GlobalAveragePooling2D, Flatten
from tensorflow.keras.models import Model, Sequential

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in {'jpg','jpeg','png'}

def build_model(model_type, num_classes, input_shape=(224,224,3)):
    if model_type == "mobilenet":
        base = MobileNetV2(weights='imagenet', include_top=False, input_shape=input_shape)
        x = GlobalAveragePooling2D()(base.output)
        x = Dense(128, activation='relu')(x)
        out = Dense(num_classes, activation='softmax')(x)
        model = Model(inputs=base.input, outputs=out)
        for layer in base.layers:
            layer.trainable = False
        return model
    elif model_type == "resnet":
        base = ResNet50(weights='imagenet', include_top=False, input_shape=input_shape)
        x = GlobalAveragePooling2D()(base.output)
        x = Dense(128, activation='relu')(x)
        out = Dense(num_classes, activation='softmax')(x)
        model = Model(inputs=base.input, outputs=out)
        for layer in base.layers:
            layer.trainable = False
        return model
    elif model_type == "vgg":
        base = VGG16(weights='imagenet', include_top=False, input_shape=input_shape)
        x = Flatten()(base.output)
        x = Dense(128, activation='relu')(x)
        out = Dense(num_classes, activation='softmax')(x)
        model = Model(inputs=base.input, outputs=out)
        for layer in base.layers:
            layer.trainable = False
        return model
    elif model_type == "simple_cnn":
        model = Sequential([
            tf.keras.layers.Conv2D(32, (3,3), activation='relu', input_shape=input_shape),
            tf.keras.layers.MaxPooling2D(2,2),
            tf.keras.layers.Conv2D(64, (3,3), activation='relu'),
            tf.keras.layers.MaxPooling2D(2,2),
            tf.keras.layers.Flatten(),
            tf.keras.layers.Dense(128, activation='relu'),
            tf.keras.layers.Dense(num_classes, activation='softmax')
        ])
        return model
    else:
        raise ValueError("Model not supported")

app = Flask(__name__)
CORS(app, supports_credentials=True)
CORS(app, resources={r"/*": {"origins": "*"}})

device_health = {
    "tomato": {"pump": 100, "fan": 100},
    "cucumber": {"pump": 100, "fan": 100},
    "pepper": {"pump": 100, "fan": 100}
}
device_usage_stats = {
    "tomato": {"pump": [], "fan": []},
    "cucumber": {"pump": [], "fan": []},
    "pepper": {"pump": [], "fan": []}
}

# --- ملفات الموديلات والبيانات ---
device_states = {
    "tomato": {"pump": False, "fan": False},
    "cucumber": {"pump": False, "fan": False},
    "pepper": {"pump": False, "fan": False}
}

device_modes = {
    "tomato": {"pump": "auto", "fan": "auto"},
    "cucumber": {"pump": "auto", "fan": "auto"},
    "pepper": {"pump": "auto", "fan": "auto"}
}

sensor_states = {
    "tomato": {"temperature": True, "humidity": True, "ph_level": True, "light_intensity": True},
    "cucumber": {"temperature": True, "humidity": True, "ph_level": True, "light_intensity": True},
    "pepper": {"temperature": True, "humidity": True, "ph_level": True, "light_intensity": True}
}

event_log = []

community_posts = []

def send_alert(user, message):
    # يمكنك لاحقًا ربطها بإرسال بريد أو رسالة واتساب أو SMS
    print(f"تنبيه للمستخدم {user}: {message}")

def simulate_temperature_step(T_now, Q_in, Q_loss, C=1000, dt=60):
    """
    T_now: درجة الحرارة الحالية [°C]
    Q_in: الطاقة الداخلة (سخان، إضاءة...) [Watt]
    Q_loss: الفقد الحراري [Watt]
    C: السعة الحرارية [Joule/°C]
    dt: الفترة الزمنية [ثانية]
    """
    # نحول الطاقة إلى جول: الطاقة[واط] × الزمن[ثانية]
    delta_Q = (Q_in - Q_loss) * dt
    delta_T = delta_Q / C
    return T_now + delta_T

def fuzzy_temp_control(T_now, T_optimal):
    delta_T = T_now - T_optimal
    if delta_T >= 3:
        return "تشغيل المروحة", "حار"
    elif delta_T <= -3:
        return "تشغيل التدفئة", "بارد"
    else:
        return "لا إجراء", "مثالي"

ALL_TASK_MODELS = {
    "env": [
        {"name": "random_forest", "label": "غابة عشوائية"},
        {"name": "linear", "label": "انحدار خطي"},
        {"name": "neural_network", "label": "الشبكة العصبية"},
        {"name": "baseline", "label": "دالة تجريبية"}
    ],
    "disease": [
        {"name": "mobilenet", "label": "MobileNet"},
        {"name": "resnet", "label": "ResNet"},
        {"name": "vgg", "label": "VGG"},
        {"name": "simple_cnn", "label": "شبكة CNN بسيطة"}
    ],
    "sensors": [
        {"name": "random_forest", "label": "غابة عشوائية"},
        {"name": "svm", "label": "SVM"},
        {"name": "baseline", "label": "دالة تجريبية"}
    ],
    "fault": [
        {"name": "random_forest", "label": "غابة عشوائية"},
        {"name": "svm", "label": "SVM"},
        {"name": "baseline", "label": "دالة تجريبية"}
    ],
    "growth": [
        {"name": "mobilenet", "label": "MobileNet"},
        {"name": "resnet", "label": "ResNet"},
        {"name": "vgg", "label": "VGG"},
        {"name": "simple_cnn", "label": "شبكة CNN بسيطة"}
    ]
}

# --- Endpoints ---
@app.route("/collect-disease-image", methods=["POST"])
def collect_disease_image():
    plant = request.form.get("plant", "unknown")
    label = request.form.get("label", "unknown")
    image = request.files.get("image")
    if not image:
        return {"status": "error", "message": "لم يتم رفع صورة"}, 400
    folder = f"data/disease_images/{plant}/{label}"
    os.makedirs(folder, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"{timestamp}.jpg")
    image.save(path)
    return {"status": "success", "message": f"تم حفظ الصورة في {path}"}

@app.route("/latest-image")
def latest_image():
    plant = request.args.get("plant", "tomato")
    import glob, os
    folder = f"data/disease_images/{plant}/unknown"
    files = glob.glob(os.path.join(folder, "*.jpg"))
    if not files:
        return {"url": ""}
    latest = max(files, key=os.path.getctime)
    # يجب أن تجعل Flask يسمح بخدمة static من هذا المجلد أو تنسخ الصورة لمجلد static
    url = f"/static/{os.path.basename(latest)}"
    return {"url": url}

import subprocess
import json

sim_process = None

@app.route("/start-sensor-simulation", methods=["POST"])
def start_sensor_simulation():
    global sim_process, current_sim_settings
    settings = request.json
    if sim_process and sim_process.poll() is None:
        return {"status": "error", "message": "المحاكاة تعمل بالفعل", "current_settings": current_sim_settings}
    sim_process = subprocess.Popen(
        ["python", "src/api/simulate_live_sensors.py", json.dumps(settings)]
    )
    current_sim_settings = settings
    return {"status": "success", "message": "تم بدء المحاكاة", "current_settings": current_sim_settings}

@app.route("/stop-sensor-simulation", methods=["POST"])
def stop_sensor_simulation():
    global sim_process, current_sim_settings
    if sim_process and sim_process.poll() is None:
        sim_process.terminate()
        sim_process = None
        current_sim_settings = None
        return {"status": "success", "message": "تم إيقاف المحاكاة"}
    return {"status": "error", "message": "لا توجد محاكاة نشطة"}

sim_process = None

@app.route("/current-sim-settings")
def current_sim_settings_api():
    global sim_process, current_sim_settings
    running = sim_process and sim_process.poll() is None
    return {
        "running": running,
        "settings": current_sim_settings if running else None
    }

@app.route("/all-sensor-data")
def all_sensor_data():
    plant = request.args.get("plant", "tomato")
    csv_path = f"data/raw/{plant}_live.csv"
    import pandas as pd
    import os
    if not os.path.exists(csv_path):
        return {"rows": []}
    try:
        df = pd.read_csv(csv_path)
        # استبدل كل NaN بـ None
        df = df.where(pd.notnull(df), None)
        rows = df.tail(100).to_dict(orient="records")
        return {"rows": rows}
    except Exception as e:
        return {"rows": []}
    
@app.route("/live-simulated-sensor-data")
def live_simulated_sensor_data():
    import random
    plant = request.args.get("plant", "tomato")
    # يمكنك تخصيص الحدود حسب النبتة أو جلبها من إعدادات افتراضية
    temperature = round(random.uniform(22, 32), 2)
    humidity = round(random.uniform(40, 80), 2)
    ph_level = round(random.uniform(6.0, 7.0), 2)
    light_intensity = round(random.uniform(300, 400), 2)
    from datetime import datetime
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return {
        "values": {
            "timestamp": now,
            "temperature": temperature,
            "humidity": humidity,
            "ph_level": ph_level,
            "light_intensity": light_intensity
        }
    }

@app.route("/clean-growth-indicators-data", methods=["POST"])
def clean_growth_indicators_data():
    import os, json
    images = request.files.getlist("images")
    labels = json.loads(request.form.get("labels"))
    save_dir = "data/clean/growth_indicators"
    os.makedirs(save_dir, exist_ok=True)
    for img in images:
        img.save(os.path.join(save_dir, img.filename))
    with open(os.path.join(save_dir, "labels.json"), "w", encoding="utf-8") as f:
        json.dump(labels, f, ensure_ascii=False, indent=2)
    return {"status": "success", "message": "تم حفظ الصور والوسوم النظيفة"}

@app.route("/feature-importance", methods=["POST"])
def feature_importance():
    return jsonify({"importances": []})

@app.route("/error-analysis", methods=["POST"])
def error_analysis():
    data = request.get_json()
    data_path = data.get("data_path")
    features = data.get("features", ["temperature", "humidity", "ph_level", "light_intensity"])
    target_col = data.get("target_col", "temperature")
    model_path = f"models/regression_model/tomato_random_forest_model.pkl"  # يمكنك جعله ديناميكياً حسب الحاجة

    import pandas as pd
    import pickle
    import numpy as np

    df = pd.read_csv(data_path)
    for col in features + [target_col]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    df = df.dropna(subset=features + [target_col])

    X = df[features]
    y = df[target_col]

    if isinstance(data_path, list):
        data_path = data_path[0]
    try:
        with open(model_path, "rb") as f:
            model = pickle.load(f)
        preds = model.predict(X)
        errors = y - preds
        abs_errors = np.abs(errors)
        analysis = {
            "متوسط الخطأ المطلق": round(float(np.mean(abs_errors)), 4),
            "أكبر خطأ مطلق": round(float(np.max(abs_errors)), 4),
            "أصغر خطأ مطلق": round(float(np.min(abs_errors)), 4),
            "الخطأ المعياري": round(float(np.std(errors)), 4),
            "عدد العينات": int(len(errors)),
            "أكبر 5 أخطاء (رقم العينة: الخطأ)": {int(i): round(float(e), 4) for i, e in abs_errors.sort_values(ascending=False).head(5).items()},
            "توزيع الأخطاء (أول 10)": [round(float(e), 4) for e in errors[:10]]
        }
    except Exception as e:
        analysis = {"خطأ": str(e)}

    return jsonify({"analysis": analysis})

@app.route("/list-files", methods=["GET"])
def list_files():
    folder = request.args.get("folder", "")
    allowed_folders = [
        "data/raw",
        "data/processed",
        "models/regression_model",
        "models/object_detection_model"
    ]
    if folder not in allowed_folders:
        return jsonify({"files": []})
    try:
        files = []
        for filename in os.listdir(folder):
            if filename.endswith(".csv") or filename.endswith(".pkl"):
                files.append({
                    "name": filename,
                    "path": os.path.join(folder, filename)
                })
        return jsonify({"files": files})
    except Exception as e:
        return jsonify({"files": [], "error": str(e)})

@app.route("/preprocess", methods=["POST", "OPTIONS"])
def clean_raw_data():
    if request.method == "OPTIONS":
        return '', 200
    data = request.get_json()
    raw_path = data.get("raw_path")
    plant = data.get("plant")
    if not raw_path or not plant:
        return jsonify({"status": "error", "message": "يرجى تحديد اسم النبتة وملف البيانات الخام"}), 400

    processed_path = f"data/processed/{plant}_train.csv"

    import pandas as pd
    import numpy as np

    df = pd.read_csv(raw_path)

    # حذف الصفوف غير المكتملة في الأعمدة الأساسية
    df = df.dropna(subset=["temperature", "humidity", "ph_level", "light_intensity", "optimal_temperature"])

    # تحويل الأعمدة الرقمية إلى أرقام والتعامل مع القيم غير الرقمية
    for col in ["temperature", "humidity", "ph_level", "light_intensity", "optimal_temperature"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')

    # حذف القيم غير المنطقية
    if "temperature" in df.columns:
        df = df[(df["temperature"] >= -10) & (df["temperature"] <= 60)]
    if "optimal_temperature" in df.columns:
        df = df[(df["optimal_temperature"] >= -10) & (df["optimal_temperature"] <= 60)]

    # حذف الصفوف المكررة
    df = df.drop_duplicates()

    # حذف الصفوف التي تحتوي على نسبة كبيرة من القيم المفقودة
    thresh = int(0.5 * len(df.columns))
    df = df.dropna(thresh=thresh)

    # تعويض القيم المفقودة في الأعمدة الرقمية بمتوسط العمود
    num_cols = df.select_dtypes(include=['number']).columns
    df[num_cols] = df[num_cols].fillna(df[num_cols].mean())

    # إعادة ضبط الفهارس
    df = df.reset_index(drop=True)

    # حفظ البيانات النظيفة
    df.to_csv(processed_path, index=False)

    return jsonify({"status": "success", "message": f"تمت عملية تنظيف البيانات بنجاح وحفظها في {processed_path}"})

@app.route("/explain-model", methods=["POST"])
def explain_model():
    data = request.get_json()
    data_path = data.get("data_path")
    df = pd.read_csv(data_path)
    feature_cols = ["temperature", "humidity", "ph_level", "light_intensity"]
    X = df[feature_cols]
    with open("models/rf_model.pkl", "rb") as f:
        model = pickle.load(f)
    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X)
    # نعيد أهم 4 ميزات أثرت في القرار لأول صف
    feature_importance = sorted(
        zip(feature_cols, shap_values[0]), key=lambda x: abs(x[1]), reverse=True
    )
    explanation = [
        {"feature": f, "impact": round(val, 3)}
        for f, val in feature_importance[:4]
    ]
    return jsonify({"explanation": explanation})

@app.route("/train-model", methods=["POST", "OPTIONS"])
def train_model():
    if request.method == "OPTIONS":
        return '', 200
    data = request.get_json()
    data_path = data.get("data_path")
    target_col = data.get("target_col")
    plant = data.get("plant")  # أضف هذا السطر
    algorithm = data.get("algorithm", "linear")  # أضف هذا السطر
    model_save_path = f"models/regression_model/{plant}_{algorithm}_model.pkl"
    features = data.get("features", ["temperature", "humidity", "ph_level", "light_intensity"])
    params = data.get("params", {})

    if not data_path or not target_col or not model_save_path:
        return jsonify({"status": "error", "message": "يرجى تحديد ملف التدريب وعمود الهدف واسم النموذج"}), 400

    import pandas as pd
    import pickle
    import time
    from sklearn.metrics import mean_squared_error, mean_absolute_error
    from math import sqrt

    from sklearn.linear_model import LinearRegression
    from sklearn.tree import DecisionTreeRegressor
    from sklearn.ensemble import RandomForestRegressor

    df = pd.read_csv(data_path)
    for col in features + [target_col]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    df = df.dropna(subset=features + [target_col])

    X = df[features]
    y = df[target_col]

    # اختيار النموذج المناسب مع المعلمات
    if algorithm == "linear":
        model = LinearRegression()
        start = time.time()
        model.fit(X, y)
        train_time = time.time() - start
        with open(model_save_path, "wb") as f:
            pickle.dump(model, f)
        preds = model.predict(X)
        score = model.score(X, y)
    elif algorithm == "decision_tree":
        model = DecisionTreeRegressor(**params)
        start = time.time()
        model.fit(X, y)
        train_time = time.time() - start
        with open(model_save_path, "wb") as f:
            pickle.dump(model, f)
        preds = model.predict(X)
        score = model.score(X, y)
    elif algorithm == "random_forest":
        model = RandomForestRegressor(**params)
        start = time.time()
        model.fit(X, y)
        train_time = time.time() - start
        with open(model_save_path, "wb") as f:
            pickle.dump(model, f)
        preds = model.predict(X)
        score = model.score(X, y)
    elif algorithm == "neural_network":
        from tensorflow.keras.models import Sequential
        from tensorflow.keras.layers import Dense
        import numpy as np

        epochs = int(params.get("epochs", 30))
        layers = int(params.get("layers", 2))
        units = int(params.get("units", 16))

        model = Sequential()
        model.add(Dense(units, activation='relu', input_shape=(len(features),)))
        for _ in range(layers - 1):
            model.add(Dense(units, activation='relu'))
        model.add(Dense(1))

        model.compile(optimizer='adam', loss='mse')
        start = time.time()
        model.fit(np.array(X), np.array(y), epochs=epochs, verbose=0)
        train_time = time.time() - start
        # احفظ النموذج بصيغة h5 وليس pkl
        model_h5_path = model_save_path.replace(".pkl", ".h5")
        model.save(model_h5_path)

        preds = model.predict(np.array(X)).flatten()
        mse = mean_squared_error(y, preds)
        score = 1 - mse / np.var(y)

        # --- احفظ ملف metrics بالاسم الصحيح ---
        import time as t
        metrics_save_path = model_h5_path + "_metrics.json"
        metrics = {
            "score": float(score),
            "last_trained": t.strftime("%Y-%m-%d %H:%M")
        }
        with open(metrics_save_path, "w", encoding="utf8") as f:
            json.dump(metrics, f, ensure_ascii=False)

    else:
        return jsonify({"status": "error", "message": "خوارزمية غير مدعومة"}), 400

    # --- حفظ ملف metrics بعد حساب score ---
    import time as t
    metrics_save_path = model_save_path + "_metrics.json"
    metrics = {
        "score": float(score),
        "last_trained": t.strftime("%Y-%m-%d %H:%M")
    }
    with open(metrics_save_path, "w", encoding="utf8") as f:
        json.dump(metrics, f, ensure_ascii=False)
    # ----------------------------------------

    mse = mean_squared_error(y, preds)
    mae = mean_absolute_error(y, preds)
    rmse = sqrt(mse)
    return jsonify({
        "status": "success",
        "message": "تم تدريب النموذج وحفظه بنجاح",
        "score": float(score),
        "metrics": {
            "mse": float(mse),
            "mae": float(mae),
            "rmse": float(rmse),
            "train_time": float(train_time)
        }
    })

@app.route("/shap-explain", methods=["POST"])
def shap_explain():
    data = request.get_json()
    features = data.get("features", [])
    # مثال: أرجع قيم SHAP عشوائية (للتجربة فقط)
    import numpy as np
    shap_values = {f: float(np.random.randn()) for f in features}
    return jsonify({"shap_values": shap_values})

@app.route("/train-growth-indicators-models", methods=["POST"])
def train_growth_indicators_models():
    import tempfile, shutil, time, json
    from sklearn.preprocessing import MultiLabelBinarizer
    from tensorflow.keras.preprocessing import image as keras_image
    import numpy as np

    images = request.files.getlist("images")
    labels_file = request.files.get("labels_file")
    models = request.form.get("models")
    epochs = int(request.form.get("epochs", 10))
    params = request.form.get("params")
    if models:
        models = json.loads(models)
    else:
        models = ["mobilenet"]
    if params:
        params = json.loads(params)
    else:
        params = {}

    # 1. حفظ الصور مؤقتًا
    temp_dir = tempfile.mkdtemp()
    img_paths = []
    for img in images:
        if not allowed_file(img.filename): continue
        img_path = os.path.join(temp_dir, img.filename)
        os.makedirs(os.path.dirname(img_path), exist_ok=True)
        img.save(img_path)
        img_paths.append(img_path)

    # 2. تحميل ملف الوسوم
    import csv
    import io

    labels_dict = None
    if labels_file:
        filename = labels_file.filename.lower()
        if filename.endswith(".json"):
            print("DEBUG: labels_file.filename =", labels_file.filename)
            print("DEBUG: labels_file.read() =", labels_file.read())
            labels_file.seek(0)
            labels_dict = json.load(labels_file)
        elif filename.endswith(".csv"):
            # قراءة ملف CSV وتحويله إلى dict
            labels_dict = {}
            content = labels_file.read().decode("utf-8")
            reader = csv.reader(io.StringIO(content))
            next(reader, None)  # تخطي الرأس
            for row in reader:
                if len(row) >= 2:
                    labels_dict[row[0]] = [l.strip() for l in row[1].split(",") if l.strip()]
        else:
            raise Exception("صيغة ملف الوسوم غير مدعومة (يجب أن يكون CSV أو JSON)")
    else:
        raise Exception("لم يتم إرسال ملف الوسوم")

    labels_list = [labels_dict.get(os.path.basename(p), []) for p in img_paths]

    # 3. تجهيز MultiLabelBinarizer
    mlb = MultiLabelBinarizer()
    Y = mlb.fit_transform(labels_list)
    num_labels = len(mlb.classes_)

    # 4. مولد بيانات
    def data_generator(img_paths, Y, batch_size=16):
        while True:
            for i in range(0, len(img_paths), batch_size):
                batch_paths = img_paths[i:i+batch_size]
                batch_labels = Y[i:i+batch_size]
                batch_imgs = []
                for path in batch_paths:
                    img = keras_image.load_img(path, target_size=(224,224))
                    img = keras_image.img_to_array(img) / 255.0
                    batch_imgs.append(img)
                yield np.array(batch_imgs), np.array(batch_labels)

    steps_per_epoch = int(np.ceil(len(img_paths)/16))
    val_split = int(0.2 * len(img_paths))
    train_paths, val_paths = img_paths[val_split:], img_paths[:val_split]
    train_Y, val_Y = Y[val_split:], Y[:val_split]

    results = []
    for model_type in models:
        try:
            model_params = params.get(model_type, {})
            # بناء النموذج
            from tensorflow.keras.applications import MobileNetV2, ResNet50, VGG16
            from tensorflow.keras.layers import Dense, GlobalAveragePooling2D, Flatten
            from tensorflow.keras.models import Model, Sequential

            if model_type == "mobilenet":
                learning_rate = model_params.get("learning_rate", 0.001)
                freeze_base = model_params.get("freeze_base", True)
                base = MobileNetV2(weights='imagenet', include_top=False, input_shape=(224,224,3))
                x = GlobalAveragePooling2D()(base.output)
                x = Dense(128, activation='relu')(x)
                out = Dense(num_labels, activation='sigmoid')(x)
                model = Model(inputs=base.input, outputs=out)
                for layer in base.layers:
                    layer.trainable = not freeze_base
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='binary_crossentropy', metrics=[tf.keras.metrics.BinaryAccuracy()])
            elif model_type == "resnet":
                learning_rate = model_params.get("learning_rate", 0.001)
                freeze_base = model_params.get("freeze_base", True)
                base = ResNet50(weights='imagenet', include_top=False, input_shape=(224,224,3))
                x = GlobalAveragePooling2D()(base.output)
                x = Dense(128, activation='relu')(x)
                out = Dense(num_labels, activation='sigmoid')(x)
                model = Model(inputs=base.input, outputs=out)
                for layer in base.layers:
                    layer.trainable = not freeze_base
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='binary_crossentropy', metrics=[tf.keras.metrics.BinaryAccuracy()])
            elif model_type == "vgg":
                learning_rate = model_params.get("learning_rate", 0.001)
                freeze_base = model_params.get("freeze_base", True)
                base = VGG16(weights='imagenet', include_top=False, input_shape=(224,224,3))
                x = Flatten()(base.output)
                x = Dense(128, activation='relu')(x)
                out = Dense(num_labels, activation='sigmoid')(x)
                model = Model(inputs=base.input, outputs=out)
                for layer in base.layers:
                    layer.trainable = not freeze_base
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='binary_crossentropy', metrics=[tf.keras.metrics.BinaryAccuracy()])
            elif model_type == "simple_cnn":
                layers = model_params.get("layers", 2)
                filters = model_params.get("filters", 32)
                learning_rate = model_params.get("learning_rate", 0.001)
                model = Sequential()
                model.add(tf.keras.layers.Conv2D(filters, (3,3), activation='relu', input_shape=(224,224,3)))
                model.add(tf.keras.layers.MaxPooling2D(2,2))
                for _ in range(layers-1):
                    model.add(tf.keras.layers.Conv2D(filters, (3,3), activation='relu'))
                    model.add(tf.keras.layers.MaxPooling2D(2,2))
                model.add(tf.keras.layers.Flatten())
                model.add(tf.keras.layers.Dense(128, activation='relu'))
                model.add(tf.keras.layers.Dense(num_labels, activation='sigmoid'))
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='binary_crossentropy', metrics=[tf.keras.metrics.BinaryAccuracy()])
            else:
                raise ValueError("Model not supported")

            start = time.time()
            history = model.fit(
                data_generator(train_paths, train_Y),
                steps_per_epoch=max(1, int(np.ceil(len(train_paths)/16))),
                epochs=epochs,
                validation_data=data_generator(val_paths, val_Y),
                validation_steps=max(1, int(np.ceil(len(val_paths)/16))),
                verbose=0
            )
            train_time = time.time() - start
            val_acc = history.history.get('val_binary_accuracy', [0])[-1]
            # احفظ النموذج
            model_save_dir = f"models/growth_indicators_model/{model_type}"
            os.makedirs(model_save_dir, exist_ok=True)
            model.save(os.path.join(model_save_dir, "model.h5"))
            metrics_path = os.path.join(model_save_dir, "metrics.json")
            metrics = {
                "accuracy": float(val_acc),
                "last_trained": time.strftime("%Y-%m-%d %H:%M")
            }
            with open(metrics_path, "w", encoding="utf8") as f:
                json.dump(metrics, f, ensure_ascii=False)           
            results.append({
                "model": model_type,
                "accuracy": float(val_acc),
                "train_time": float(train_time)
            })
        except Exception as e:
            results.append({
                "model": model_type,
                "error": str(e)
            })
    shutil.rmtree(temp_dir)
    return jsonify({"results": results})

@app.route("/list-images-in-folder")
def list_images_in_folder():
    folder = request.args.get("folder")
    base_dir = BASE_GROWTH_DIR
    folder_path = os.path.join(base_dir, folder)
    if not os.path.isdir(folder_path):
        return jsonify({"images": []})
    images = [f for f in os.listdir(folder_path) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
    # أعد الأسماء مع اسم المجلد إذا لزم الأمر
    images = [f"{folder}/{img}" for img in images]
    return jsonify({"images": images})

@app.route("/growth-indicators-labels")
def growth_indicators_labels():
    import os
    file = request.args.get("file")
    path = os.path.join(BASE_GROWTH_DIR, file)
    if os.path.exists(path):
        return send_from_directory(BASE_GROWTH_DIR, file)
    else:
        return "", 404

@app.route("/list-growth-indicators-data", methods=["GET"])
def list_growth_indicators_data():
    import os
    import csv
    import json
    data_dir = "data/clean/growth_indicators"
    images = []
    labels_dict = {}

    # جلب الصور
    if os.path.exists(data_dir):
        images = [f for f in os.listdir(data_dir) if f.lower().endswith((".jpg", ".jpeg", ".png"))]

    # جلب الوسوم (من labels.csv أو labels.json)
    csv_path = os.path.join(data_dir, "labels.csv")
    json_path = os.path.join(data_dir, "labels.json")
    if os.path.exists(csv_path):
        with open(csv_path, encoding="utf-8") as f:
            reader = csv.reader(f)
            next(reader, None)  # skip header
            for row in reader:
                if len(row) >= 2:
                    labels_dict[row[0]] = [l.strip() for l in row[1].split(",") if l.strip()]
    elif os.path.exists(json_path):
        with open(json_path, encoding="utf-8") as f:
            labels_dict = json.load(f)

    # دمج الصور مع وسومها
    data = []
    for img in images:
        data.append({
            "image": img,
            "labels": labels_dict.get(img, [])
        })
    return jsonify({"data": data})

@app.route("/add-growth-image", methods=["POST"])
def add_growth_image():
    import os
    import csv

    image = request.files.get("image")
    labels = request.form.get("labels")  # "green,seedling"
    if not image or not labels:
        return {"status": "error", "message": "يرجى رفع صورة واختيار وسوم"}, 400

    save_dir = "data/clean/growth_indicators"
    os.makedirs(save_dir, exist_ok=True)
    img_path = os.path.join(save_dir, image.filename)
    image.save(img_path)

    csv_path = os.path.join(save_dir, "labels.csv")
    file_exists = os.path.exists(csv_path)
    # إذا كانت الصورة موجودة مسبقًا في CSV، احذف السطر القديم
    rows = []
    if file_exists:
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.reader(f)
            rows = list(reader)
        rows = [row for row in rows if row[0] != image.filename]
    else:
        rows = [["image", "labels"]]
    rows.append([image.filename, labels])
    with open(csv_path, "w", newline='', encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerows(rows)
    return {"status": "success", "message": "تمت إضافة الصورة وتحديث ملف الوسوم"}

@app.route("/delete-growth-image", methods=["POST"])
def delete_growth_image():
    import os
    import csv
    data = request.get_json()
    img_name = data.get("image")
    save_dir = "data/clean/growth_indicators"
    img_path = os.path.join(save_dir, img_name)
    if os.path.exists(img_path):
        os.remove(img_path)
    csv_path = os.path.join(save_dir, "labels.csv")
    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        rows = [row for row in rows if row[0] != img_name]
        with open(csv_path, "w", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
    return {"status": "success", "message": "تم حذف الصورة والوسوم"}

@app.route("/delete-growth-label", methods=["POST"])
def delete_growth_label():
    import os
    import csv
    data = request.get_json()
    img_name = data.get("image")
    label = data.get("label")
    save_dir = "data/clean/growth_indicators"
    csv_path = os.path.join(save_dir, "labels.csv")
    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8") as f:
            rows = list(csv.reader(f))
        for row in rows:
            if row[0] == img_name:
                labels = [l.strip() for l in row[1].split(",") if l.strip() and l.strip() != label]
                row[1] = ",".join(labels)
        with open(csv_path, "w", newline='', encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerows(rows)
    return {"status": "success", "message": "تم حذف الوسم من الصورة"}

@app.route("/list-growth-folders-csvs", methods=["GET"])
def list_growth_folders_csvs():
    import os
    base_dir = BASE_GROWTH_DIR
    folders = []
    csvs = []
    if os.path.exists(base_dir):
        for entry in os.listdir(base_dir):
            path = os.path.join(base_dir, entry)
            if os.path.isdir(path):
                folders.append(entry)
            elif entry.lower().endswith((".csv", ".json")):
                csvs.append(entry)
    return jsonify({"folders": folders, "csvs": csvs})

@app.route("/download-growth-data", methods=["POST"])
def download_growth_data():
    import os, zipfile, io, json
    data = request.get_json()
    folders = data.get("folders", [])
    csv_files = data.get("csvs", [])
    base_dir = BASE_GROWTH_DIR
    mem_zip = io.BytesIO()
    with zipfile.ZipFile(mem_zip, "w") as zf:
        # أضف الصور من المجلدات المختارة
        for folder in folders:
            folder_path = os.path.join(base_dir, folder)
            if os.path.isdir(folder_path):
                for fname in os.listdir(folder_path):
                    if fname.lower().endswith((".jpg", ".jpeg", ".png")):
                        zf.write(os.path.join(folder_path, fname), arcname=f"{folder}/{fname}")
        # أضف ملفات csv المختارة
        for csvf in csv_files:
            csv_path = os.path.join(base_dir, csvf)
            if os.path.isfile(csv_path):
                zf.write(csv_path, arcname=csvf)
    mem_zip.seek(0)
    return (
        mem_zip.read(),
        200,
        {
            "Content-Type": "application/zip",
            "Content-Disposition": "attachment; filename=growth_data.zip"
        }
    )

from flask import send_from_directory

@app.route("/growth-indicators-image/<path:filename>")
def growth_indicators_image(filename):
    return send_from_directory(BASE_GROWTH_DIR, filename)

@app.route("/train-disease-models", methods=["POST"])
def train_disease_models():
    images = request.files.getlist("images")
    labels = request.form.getlist("labels")
    models = request.form.get("models")
    epochs = int(request.form.get("epochs", 10))
    params = request.form.get("params")
    if models:
        import json
        models = json.loads(models)
    else:
        models = ["mobilenet"]
    if params:
        import json
        params = json.loads(params)
    else:
        params = {}

    temp_dir = tempfile.mkdtemp()
    label_set = set(labels)
    for img, label in zip(images, labels):
        if not allowed_file(img.filename): continue
        label_dir = os.path.join(temp_dir, label)
        os.makedirs(label_dir, exist_ok=True)
        img.save(os.path.join(label_dir, img.filename))
    datagen = ImageDataGenerator(rescale=1./255, validation_split=0.2)
    train_gen = datagen.flow_from_directory(
        temp_dir, target_size=(224,224), batch_size=16, class_mode='categorical', subset='training')
    val_gen = datagen.flow_from_directory(
        temp_dir, target_size=(224,224), batch_size=16, class_mode='categorical', subset='validation')
    num_classes = train_gen.num_classes

    results = []
    for model_type in models:
        try:
            model_params = params.get(model_type, {})
            # إعداد المعلمات الخاصة بكل نموذج
            if model_type == "mobilenet":
                learning_rate = model_params.get("learning_rate", 0.001)
                freeze_base = model_params.get("freeze_base", True)
                base = MobileNetV2(weights='imagenet', include_top=False, input_shape=(224,224,3))
                x = GlobalAveragePooling2D()(base.output)
                x = Dense(128, activation='relu')(x)
                out = Dense(num_classes, activation='softmax')(x)
                model = Model(inputs=base.input, outputs=out)
                for layer in base.layers:
                    layer.trainable = not freeze_base
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='categorical_crossentropy', metrics=['accuracy'])
            elif model_type == "resnet":
                learning_rate = model_params.get("learning_rate", 0.001)
                freeze_base = model_params.get("freeze_base", True)
                base = ResNet50(weights='imagenet', include_top=False, input_shape=(224,224,3))
                x = GlobalAveragePooling2D()(base.output)
                x = Dense(128, activation='relu')(x)
                out = Dense(num_classes, activation='softmax')(x)
                model = Model(inputs=base.input, outputs=out)
                for layer in base.layers:
                    layer.trainable = not freeze_base
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='categorical_crossentropy', metrics=['accuracy'])
            elif model_type == "vgg":
                learning_rate = model_params.get("learning_rate", 0.001)
                freeze_base = model_params.get("freeze_base", True)
                base = VGG16(weights='imagenet', include_top=False, input_shape=(224,224,3))
                x = Flatten()(base.output)
                x = Dense(128, activation='relu')(x)
                out = Dense(num_classes, activation='softmax')(x)
                model = Model(inputs=base.input, outputs=out)
                for layer in base.layers:
                    layer.trainable = not freeze_base
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='categorical_crossentropy', metrics=['accuracy'])
            elif model_type == "simple_cnn":
                layers = model_params.get("layers", 2)
                filters = model_params.get("filters", 32)
                learning_rate = model_params.get("learning_rate", 0.001)
                model = Sequential()
                model.add(tf.keras.layers.Conv2D(filters, (3,3), activation='relu', input_shape=(224,224,3)))
                model.add(tf.keras.layers.MaxPooling2D(2,2))
                for _ in range(layers-1):
                    model.add(tf.keras.layers.Conv2D(filters, (3,3), activation='relu'))
                    model.add(tf.keras.layers.MaxPooling2D(2,2))
                model.add(tf.keras.layers.Flatten())
                model.add(tf.keras.layers.Dense(128, activation='relu'))
                model.add(tf.keras.layers.Dense(num_classes, activation='softmax'))
                model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate), loss='categorical_crossentropy', metrics=['accuracy'])
            else:
                raise ValueError("Model not supported")

            import time
            start = time.time()
            history = model.fit(train_gen, validation_data=val_gen, epochs=epochs, verbose=0)
            train_time = time.time() - start
            val_acc = history.history.get('val_binary_accuracy', [0])[-1]
            results.append({
                "model": model_type,
                "accuracy": float(val_acc),
                "train_time": float(train_time)
            })
        except Exception as e:
            results.append({
                "model": model_type,
                "error": str(e)
            })
    shutil.rmtree(temp_dir)
    return jsonify({"results": results})

# القرار الذكي مع الزمن ---
@app.route("/smart-decision", methods=["POST"])
def smart_decision():
    import numpy as np
    from tensorflow.keras.models import load_model
    from tensorflow.keras.preprocessing import image as keras_image
    import pickle
    import os

    plant = request.form.get("plant", "unknown")
    image = request.files.get("image")
    window_minutes = int(request.form.get("window_minutes", 15))
    sensor_source = request.form.get("sensor_source", "real")
    model_type = request.form.get("model_type", "thermal")
    Q_in = float(request.form.get("Q_in", 80))
    Q_loss = float(request.form.get("Q_loss", 40))
    C = float(request.form.get("C", 1100))
    dt = float(request.form.get("dt", 1800))

    # أسماء النماذج المختارة
    env_model = request.form.get("env_model", "random_forest")
    disease_model = request.form.get("disease_model", "mobilenet")
    sensors_model = request.form.get("sensors_model", "random_forest")
    fault_model = request.form.get("fault_model", "random_forest")
    growth_model = request.form.get("growth_model", "mobilenet")

    # --- الجديد: ربط التجربة ---
    experiment_id = request.form.get("experiment_id")

    # حفظ صورة النبات
    os.makedirs("tmp", exist_ok=True)
    img_path = os.path.join("tmp", f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg")
    image.save(img_path)

    # 1. كشف المرض
    try:
        disease_model_path = f"models/disease_model/{disease_model}/model.h5"
        if not os.path.exists(disease_model_path):
            raise Exception("لم يتم تدريب نموذج الأمراض المختار بعد")
        model = load_model(disease_model_path)
        img = keras_image.load_img(img_path, target_size=(224,224))
        x = keras_image.img_to_array(img) / 255.0
        x = np.expand_dims(x, axis=0)
        preds = model.predict(x)[0]
        disease_idx = int(np.argmax(preds))
        disease_classes = ["سليم", "مرض فطري", "مرض بكتيري", "نقص ماء", "نقص ضوء", "نقص سماد", "إجهاد حراري"]
        disease = disease_classes[disease_idx]
        disease_conf = float(np.max(preds))
        disorder = None
        if disease in ["نقص ماء", "نقص ضوء", "نقص سماد", "إجهاد حراري"]:
            disorder = disease
    except Exception as e:
        disease, disease_conf, disorder = predict_disease_and_disorder(img_path)

    # 2. كشف مرحلة النمو
    try:
        growth_model_path = f"models/growth_indicators_model/{growth_model}/model.h5"
        if not os.path.exists(growth_model_path):
            raise Exception("لم يتم تدريب نموذج النمو المختار بعد")
        model = load_model(growth_model_path)
        img = keras_image.load_img(img_path, target_size=(224,224))
        x = keras_image.img_to_array(img) / 255.0
        x = np.expand_dims(x, axis=0)
        preds = model.predict(x)[0]
        growth_classes = ["شتلة", "نمو", "مزهر", "ناضجة"]
        growth_stage = growth_classes[int(np.argmax(preds))]
    except Exception:
        growth_stage = "غير محدد"

    # 3. جلب القيم الحية
    if sensor_source == "sim":
        import random
        stats = {
            "temperature_mean": round(random.uniform(22, 32), 2),
            "humidity_mean": round(random.uniform(40, 80), 2),
            "ph_level_mean": round(random.uniform(6.0, 7.0), 2),
            "light_intensity_mean": round(random.uniform(300, 400), 2),
            "temperature_std": 1.0,
            "humidity_std": 2.0,
            "ph_level_std": 0.1,
            "light_intensity_std": 10.0,
            "start_time": None,
            "end_time": None,
            "n_samples": 1
        }
    else:
        stats = get_recent_sensor_stats(plant, window_minutes=window_minutes)
        if stats is None:
            return {"status": "error", "message": "لا توجد قراءات مستشعرات حديثة كافية"}, 400

    # 4. توقع الظروف المثلى
    try:
        env_model_path = f"models/regression_model/{plant}_{env_model}_model.pkl"
        if not os.path.exists(env_model_path):
            raise Exception("لم يتم تدريب نموذج الظروف المثلى المختار بعد")
        with open(env_model_path, "rb") as f:
            model = pickle.load(f)
        X = np.array([[stats["temperature_mean"], stats["humidity_mean"], stats["ph_level_mean"], stats["light_intensity_mean"]]])
        y_pred = model.predict(X)[0]
        optimal = {
            "temperature": float(y_pred[0]),
            "humidity": float(y_pred[1]),
            "ph_level": float(y_pred[2]),
            "light_intensity": float(y_pred[3])
        }
    except Exception:
        optimal = predict_optimal_env(plant)

    # 5. كشف الأعطال (fault_model)
    fault_info = {}
    try:
        fault_model_path = f"models/fault_model/{plant}_{fault_model}_model.pkl"
        if not os.path.exists(fault_model_path):
            raise Exception("لم يتم تدريب نموذج الأعطال المختار بعد")
        with open(fault_model_path, "rb") as f:
            model = pickle.load(f)
        features = np.array([[stats["temperature_mean"], stats["humidity_mean"]]])
        fault_pred = model.predict(features)[0]
        fault_info = {"fault_pred": int(fault_pred)}
    except Exception:
        fault_info = {}

    # 6. بقية المنطق (diffs, notes, actions)
    diffs = {
        "temperature": stats["temperature_mean"] - optimal["temperature"],
        "humidity": stats["humidity_mean"] - optimal["humidity"],
        "ph_level": stats["ph_level_mean"] - optimal["ph_level"],
        "light_intensity": stats["light_intensity_mean"] - optimal["light_intensity"]
    }
    notes = []
    actions = []

    if disease != "سليم" and disease_conf > 0.8:
        actions.append(f"إجراء علاجي: {disease}")
        notes.append(f"تم كشف مرض {disease} بالصور بثقة عالية")
    if disorder:
        actions.append(f"ملاحظة اضطراب: {disorder}")
        notes.append(f"تم كشف اضطراب بالصور: {disorder}")
    if growth_stage and growth_stage != "غير محدد":
        notes.append(f"مرحلة النمو الحالية: {growth_stage}")
    if fault_info.get("fault_pred") == 1:
        actions.append("🚨 تحذير: احتمال عطل قريب")
        notes.append("كشف نموذج الأعطال احتمال وجود عطل")

    if diffs["humidity"] < -15:
        actions.append("تشغيل الري")
        notes.append("الرطوبة أقل بكثير من المثلى")
    if diffs["ph_level"] < -0.5:
        actions.append("إضافة سماد")
        notes.append("PH منخفض عن المثلى")
    if diffs["light_intensity"] < -100:
        actions.append("تشغيل الإضاءة")
        notes.append("شدة الإضاءة أقل من المثلى")
    if diffs["temperature"] > 7:
        actions.append("تشغيل التهوية")
        notes.append("درجة الحرارة أعلى من المثلى")

    if not actions:
        actions.append("لا إجراء")
        notes.append("كل القيم قريبة من المثلى ولا يوجد أمراض أو اضطرابات أو خلل في النمو أو أعطال")

    # --- تسجيل الحدث في السجل العام وسجل التجربة المحددة (إن وجد) ---
    device_status = device_states.get(plant, {}).copy() if plant in device_states else {}
    event = {
        "time": datetime.now().isoformat(),
        "plant": plant,
        "disease": disease,
        "disease_conf": disease_conf,
        "growth_stage": growth_stage,
        "disorder": disorder,
        "sensor_stats": stats,
        "optimal": optimal,
        "fault": fault_info,
        "diffs": diffs,
        "actions": actions,
        "notes": notes,
        "window_minutes": window_minutes,
        "device_status": device_status
    }
    event_log.append(event)
    # إذا أرسلت experiment_id، أضف الحدث لسجل التجربة المناسبة
    if experiment_id:
        try:
            for exp in experiments:
                if exp["id"] == int(experiment_id):
                    exp["events"].append(event)
                    break
        except Exception as e:
            print("خطأ في إضافة الحدث لتجربة:", e)
    return jsonify({"status": "success", "message": f"تم إرسال الأمر للجهاز {device} ({action}) بنجاح"})

    # 7. توقع النموذج الحراري
    T_pred = None
    T_now = stats["temperature_mean"]
    T_opt = optimal["temperature"]

    if model_type == "thermal":
        T_pred = simulate_temperature_step(T_now, Q_in, Q_loss, C, dt=dt)
        action_fuzzy, temp_state = fuzzy_temp_control(T_now, T_opt)
        actions.append(f"منطق ضبابي: {action_fuzzy}")
        notes.append(f"تقييم ضبابي: {temp_state} (فرق={T_now-T_opt:.1f}°C)")
    elif model_type == "ml":
        T_pred = None

    return {
        "status": "success",
        "actions": actions,
        "notes": notes,
        "disease": disease,
        "disease_conf": disease_conf,
        "disorder": disorder,
        "growth_stage": growth_stage,
        "sensor_stats": stats,
        "optimal": optimal,
        "fault": fault_info,
        "diffs": diffs,
        "window_minutes": window_minutes,
        "thermal_prediction": T_pred,
        "C_value": C,
        "Q_in": Q_in,
        "Q_loss": Q_loss,
        "dt": dt,
        "model_type": model_type
    }

import os
import json
import glob
from datetime import datetime

@app.route("/list-trained-models", methods=["GET"])
def list_trained_models():
    import os, json
    from datetime import datetime

    # النبتات المدعومة في النظام
    plants = ["tomato", "cucumber", "pepper"]

    ALL_TASK_MODELS = {
        "env": [
            {"name": "random_forest", "label": "غابة عشوائية"},
            {"name": "linear", "label": "انحدار خطي"},
            {"name": "neural_network", "label": "شبكة عصبية"},
            {"name": "decision_tree", "label": "شجرة القرار"},
        ],
        "disease": [
            {"name": "mobilenet", "label": "MobileNet"},
            {"name": "resnet", "label": "ResNet"},
            {"name": "vgg", "label": "VGG"},
            {"name": "simple_cnn", "label": "شبكة CNN بسيطة"}
        ],
        "sensors": [
            {"name": "random_forest", "label": "غابة عشوائية"},
            {"name": "svm", "label": "SVM"},
            {"name": "baseline", "label": "دالة تجريبية"}
        ],
        "fault": [
            {"name": "random_forest", "label": "غابة عشوائية"},
            {"name": "svm", "label": "SVM"},
            {"name": "baseline", "label": "دالة تجريبية"}
        ],
        "growth": [
            {"name": "mobilenet", "label": "MobileNet"},
            {"name": "resnet", "label": "ResNet"},
            {"name": "vgg", "label": "VGG"},
            {"name": "simple_cnn", "label": "شبكة CNN بسيطة"}
        ]
    }

    def env_models():
        result = []
        for plant in plants:
            for m in ALL_TASK_MODELS["env"]:
                alg = m["name"]
                if alg == "neural_network":
                    filename = f"models/regression_model/{plant}_{alg}_model.h5"
                else:
                    filename = f"models/regression_model/{plant}_{alg}_model.pkl"
                metrics_path = filename + "_metrics.json"
                found = os.path.exists(filename)
                acc, last_trained = None, None
                if found and os.path.exists(metrics_path):
                    try:
                        with open(metrics_path, "r", encoding="utf8") as f:
                            metrics = json.load(f)
                            acc = metrics.get("score")
                            last_trained = metrics.get("last_trained")
                    except Exception:
                        pass
                if found and not last_trained:
                    last_trained = datetime.fromtimestamp(os.path.getmtime(filename)).strftime("%Y-%m-%d %H:%M")
                result.append({
                    "name": alg,
                    "plant": plant,
                    "label": m["label"],
                    "trained": found,
                    "accuracy": acc,
                    "last_trained": last_trained
                })
        return result

    def disease_models():
        result = []
        for m in ALL_TASK_MODELS["disease"]:
            alg = m["name"]
            folder = f"models/disease_model/{alg}"
            filename = f"{folder}/model.h5"
            metrics_path = f"{folder}/metrics.json"
            found = os.path.exists(filename)
            acc, last_trained = None, None
            if found and os.path.exists(metrics_path):
                try:
                    with open(metrics_path, "r", encoding="utf8") as f:
                        metrics = json.load(f)
                        acc = metrics.get("accuracy")
                        last_trained = metrics.get("last_trained")
                except Exception:
                    pass
            if found and not last_trained:
                last_trained = datetime.fromtimestamp(os.path.getmtime(filename)).strftime("%Y-%m-%d %H:%M")
            result.append({
                "name": alg,
                "label": m["label"],
                "trained": found,
                "accuracy": acc,
                "last_trained": last_trained
            })
        return result

    def sensors_models():
        result = []
        for m in ALL_TASK_MODELS["sensors"]:
            alg = m["name"]
            filename = f"models/sensors_model/{alg}_model.pkl"
            metrics_path = filename + "_metrics.json"
            found = os.path.exists(filename)
            acc, last_trained = None, None
            if found and os.path.exists(metrics_path):
                try:
                    with open(metrics_path, "r", encoding="utf8") as f:
                        metrics = json.load(f)
                        acc = metrics.get("accuracy")
                        last_trained = metrics.get("last_trained")
                except Exception:
                    pass
            if found and not last_trained:
                last_trained = datetime.fromtimestamp(os.path.getmtime(filename)).strftime("%Y-%m-%d %H:%M")
            result.append({
                "name": alg,
                "label": m["label"],
                "trained": found,
                "accuracy": acc,
                "last_trained": last_trained
            })
        return result

    def fault_models():
        result = []
        for m in ALL_TASK_MODELS["fault"]:
            alg = m["name"]
            filename = f"models/fault_model/{alg}_model.pkl"
            metrics_path = filename + "_metrics.json"
            found = os.path.exists(filename)
            acc, last_trained = None, None
            if found and os.path.exists(metrics_path):
                try:
                    with open(metrics_path, "r", encoding="utf8") as f:
                        metrics = json.load(f)
                        acc = metrics.get("accuracy")
                        last_trained = metrics.get("last_trained")
                except Exception:
                    pass
            if found and not last_trained:
                last_trained = datetime.fromtimestamp(os.path.getmtime(filename)).strftime("%Y-%m-%d %H:%M")
            result.append({
                "name": alg,
                "label": m["label"],
                "trained": found,
                "accuracy": acc,
                "last_trained": last_trained
            })
        return result

    def growth_models():
        result = []
        for m in ALL_TASK_MODELS["growth"]:
            alg = m["name"]
            folder = f"models/growth_indicators_model/{alg}"
            filename = f"{folder}/model.h5"
            metrics_path = f"{folder}/metrics.json"
            found = os.path.exists(filename)
            acc, last_trained = None, None
            if found and os.path.exists(metrics_path):
                try:
                    with open(metrics_path, "r", encoding="utf8") as f:
                        metrics = json.load(f)
                        acc = metrics.get("accuracy")
                        last_trained = metrics.get("last_trained")
                except Exception:
                    pass
            if found and not last_trained:
                last_trained = datetime.fromtimestamp(os.path.getmtime(filename)).strftime("%Y-%m-%d %H:%M")
            result.append({
                "name": alg,
                "label": m["label"],
                "trained": found,
                "accuracy": acc,
                "last_trained": last_trained
            })
        return result

    return jsonify({
        "env": env_models(),
        "disease": disease_models(),
        "sensors": sensors_models(),
        "fault": fault_models(),
        "growth": growth_models()
    })

@app.route("/device-status")
def device_status():
    plant = request.args.get("plant")
    return {
        "status": device_states.get(plant, {}),
        "modes": device_modes.get(plant, {})
    }

@app.route("/event-log")
def get_event_log():
    return {"log": event_log[-50:]}  # آخر 50 حدث فقط

@app.route("/control-device", methods=["POST"])
def control_device():
    data = request.get_json()
    plant = data.get("plant")
    device = data.get("device")
    action = data.get("action")
    experiment_id = data.get("experiment_id")
    # snapshot القيم البيئية
    sensor_stats = None
    try:
        sensor_stats = get_recent_sensor_stats(plant, window_minutes=15)
    except Exception:
        sensor_stats = None
    # snapshot حالة الأجهزة
    device_status = device_states.get(plant, {}).copy() if plant in device_states else {}
    event = {
        "time": datetime.now().isoformat(),
        "plant": plant,
        "device": device,
        "action": action,
        "sensor_stats": sensor_stats,
        "device_status": device_status
    }
    event_log.append(event)
    print(f"أمر تحكم: النبتة={plant} | الجهاز={device} | الأمر={action}")
    # --- تتبع الاستخدام ومؤشر الصحة الاستباقي ---
    now = datetime.now().timestamp()
    device_usage_stats.setdefault(plant, {}).setdefault(device, []).append({"action": action, "time": now})
    recent = [x for x in device_usage_stats[plant][device] if now - x["time"] < 3600]
    if len(recent) > 10:
        device_health[plant][device] = max(0, device_health[plant][device] - 5)
    else:
        device_health[plant][device] = min(100, device_health[plant][device] + 1)
    # --- أضف ربط الحدث بالتجربة النشطة ---
    if experiment_id:
        try:
            for exp in experiments:
                if exp["id"] == int(experiment_id):
                    exp.setdefault("events", []).append(event)
                    save_experiments()
                    break
        except Exception as e:
            print("خطأ في إضافة حدث التحكم لتجربة:", e)
    return jsonify({"status": "success", "message": f"تم إرسال الأمر للجهاز {device} ({action}) بنجاح"})

@app.route("/set-device-mode", methods=["POST"])
def set_device_mode():
    data = request.get_json()
    plant = data.get("plant")
    device = data.get("device")
    mode = data.get("mode")  # "auto" أو "manual"
    if plant and device and mode in ["auto", "manual"]:
        device_modes.setdefault(plant, {})[device] = mode
        return jsonify({"status": "success", "message": f"تم تغيير وضع {device} إلى {mode} للنبتة {plant}"})
    return jsonify({"status": "error", "message": "بيانات غير صحيحة"}), 400

@app.route("/device-health")
def get_device_health():
    plant = request.args.get("plant")
    return {"health": device_health.get(plant, {})}

@app.route("/predict-fault", methods=["POST"])
def predict_fault():
    data = request.get_json()
    plant = data.get("plant")
    device = data.get("device")
    # مثال: احسب الميزات الحية (مدة التشغيل، عدد مرات التشغيل في الساعة الأخيرة)
    now = datetime.now().timestamp()
    usage = device_usage_stats.get(plant, {}).get(device, [])
    recent = [x for x in usage if now - x["time"] < 3600]
    duration = 0
    if usage and usage[-1]["action"] == "on":
        duration = now - usage[-1]["time"]
    num_starts_last_hour = sum(1 for x in recent if x["action"] == "on")
    features = [[duration, num_starts_last_hour]]

    # حمّل النموذج
    try:
        with open("models/fault_detector.pkl", "rb") as f:
            model = pickle.load(f)
        pred = model.predict(features)[0]  # -1 = شذوذ (خطر)، 1 = طبيعي
        score = model.decision_function(features)[0]
        return jsonify({
            "fault_risk": int(pred == -1),
            "anomaly_score": float(score),
            "duration": duration,
            "num_starts_last_hour": num_starts_last_hour
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/sensor-status")
def sensor_status():
    plant = request.args.get("plant")
    return {"status": sensor_states.get(plant, {})}

@app.route("/toggle-sensor", methods=["POST"])
def toggle_sensor():
    data = request.get_json()
    plant = data.get("plant")
    sensor = data.get("sensor")
    state = data.get("state")  # True أو False
    if plant and sensor in sensor_states.get(plant, {}):
        sensor_states[plant][sensor] = bool(state)
        return jsonify({"status": "success", "message": f"تم {'تفعيل' if state else 'إيقاف'} المستشعر {sensor} للنبتة {plant}"})
    return jsonify({"status": "error", "message": "بيانات غير صحيحة"}), 400

@app.route("/agri-assistant", methods=["POST"])
def agri_assistant():
    data = request.get_json()
    question = data.get("question", "")
    # هنا يمكنك ربط OpenAI أو أي نموذج محلي
    # مثال بسيط:
    if "ري" in question:
        answer = "ننصحك بري الطماطم في الصباح الباكر أو بعد الغروب."
    else:
        answer = "سؤالك مهم! قريبًا سأتمكن من الإجابة عليه بشكل أذكى."
    return jsonify({"answer": answer})

@app.route("/community-posts", methods=["GET", "POST"])
def community_posts_api():
    global community_posts
    if request.method == "POST":
        data = request.get_json()
        community_posts.append({"text": data.get("text", "")})
    return jsonify({"posts": community_posts[-20:]})

@app.route("/weekly-report")
def weekly_report():
    plant = request.args.get("plant", "tomato")
    # مثال: تحليل بسيط (يمكنك تطويره لاحقًا)
    report = f"خلال الأسبوع الماضي، كانت الرطوبة في {plant} منخفضة في 3 أيام. ننصح بزيادة الري."
    return jsonify({"report": report})

@app.route("/environmental-impact")
def environmental_impact():
    plant = request.args.get("plant", "tomato")
    # مثال: حساب بسيط (يمكنك تطويره لاحقًا)
    impact = f"تم توفير 20% من استهلاك المياه في {plant} هذا الشهر بفضل الأتمتة الذكية."
    return jsonify({"impact": impact})

from datetime import datetime

experiments = []
greenhouses = []
load_experiments()
load_greenhouses()

@app.route("/start-experiment", methods=["POST"])
def start_experiment():
    data = request.json
    exp_id = len(experiments) + 1
    experiment = {
        "id": exp_id,
        "name": data.get("name", f"Experiment {exp_id}"),
        "plant": data.get("plant"),
        "plantCount": data.get("plantCount", 0),
        "models": data.get("models", {}),
        "start_time": data.get("start_time") or datetime.now().isoformat(),
        "end_time": None,
        "events": [],
        "final_yield": [],
        "notes": [data.get("notes", "")]
    }
    experiments.append(experiment)
    save_experiments()   # <-- أضف هذا السطر
    return {"status": "success", "experiment_id": exp_id}

@app.route("/list-experiments", methods=["GET"])
def list_experiments():
    exps = []
    for exp in experiments:
        exps.append({
            **exp,
            "events": exp["events"][-20:]  # آخر 20 حدث
        })
    return {"experiments": exps}

@app.route("/set-experiment-yield", methods=["POST"])
def set_experiment_yield():
    data = request.get_json()
    exp_id = data.get("experiment_id")
    metric_and_value = data.get("final_yield")  # مثلاً: "yield_weight:3.5"
    metric_label = data.get("yield_metric_label", "")
    notes = data.get("notes", "")
    date = data.get("date", datetime.now().isoformat())
    for exp in experiments:
        if exp["id"] == int(exp_id):
            # حول لسجل جديد في القائمة
            if isinstance(exp["final_yield"], list):
                exp["final_yield"].append({
                    "metric": metric_and_value.split(":")[0] if ":" in metric_and_value else metric_and_value,
                    "value": metric_and_value.split(":")[1] if ":" in metric_and_value else "",
                    "label": metric_label,
                    "date": date,
                    "notes": notes
                })
            else:
                exp["final_yield"] = [{
                    "metric": metric_and_value.split(":")[0] if ":" in metric_and_value else metric_and_value,
                    "value": metric_and_value.split(":")[1] if ":" in metric_and_value else "",
                    "label": metric_label,
                    "date": date,
                    "notes": notes
                }]
            if notes:
                exp["notes"].append(notes)
            save_experiments()  # <-- أضف هذا السطر
            return {"status": "success"}
    return {"status": "error", "message": "Experiment not found"}, 404

@app.route("/end-experiment", methods=["POST"])
def end_experiment():
    data = request.get_json()
    exp_id = data.get("experiment_id")
    end_time = data.get("end_time", datetime.now().isoformat())
    for exp in experiments:
        if exp["id"] == int(exp_id):
            exp["end_time"] = end_time
            save_experiments()
            return {"status": "success"}
    return {"status": "error", "message": "Experiment not found"}, 404

@app.route("/delete-experiment", methods=["POST"])
def delete_experiment():
    data = request.get_json()
    exp_id = data.get("experiment_id")
    global experiments
    before = len(experiments)
    experiments = [exp for exp in experiments if exp["id"] != int(exp_id)]
    after = len(experiments)
    if after < before:
        save_experiments()   # <-- أضف هذا السطر
        return {"status": "success"}
    else:
        return {"status": "error", "message": "Experiment not found"}, 404
    
@app.route("/update-experiment", methods=["POST"])
def update_experiment():
    data = request.get_json()
    exp_id = data.get("experiment_id")
    for exp in experiments:
        if exp["id"] == int(exp_id):
            # عدل الحقول المراد تعديلها فقط
            for key in ['name', 'plant', 'plantCount', 'models', 'notes']:
                if key in data:
                    exp[key] = data[key]
            save_experiments()
            return {"status": "success", "experiment": exp}
    return {"status": "error", "message": "Experiment not found"}, 404

greenhouses = []
@app.route("/list-greenhouses")
def list_greenhouses():
    return {"greenhouses": greenhouses}

@app.route("/add-greenhouse", methods=["POST"])
def add_greenhouse():
    data = request.get_json()
    g = {
      "id": len(greenhouses)+1,
      "name": data.get("name"),
      "location": data.get("location"),
      "settings": data.get("settings")
    }
    greenhouses.append(g)
    save_greenhouses()
    return {"status": "success", "greenhouse": g}

@app.route("/delete-greenhouse", methods=["POST"])
def delete_greenhouse():
    data = request.get_json()
    gh_id = data.get("id")
    global greenhouses
    before = len(greenhouses)
    greenhouses = [g for g in greenhouses if str(g.get("id")) != str(gh_id)]
    after = len(greenhouses)
    if after < before:
        return {"status": "success"}
    else:
        return {"status": "error", "message": "Greenhouse not found"}, 404

@app.route("/update-greenhouse", methods=["POST"])
def update_greenhouse():
    data = request.get_json()
    gh_id = data.get("id")
    for gh in greenhouses:
        if str(gh.get("id")) == str(gh_id):
            for key in ["name", "location", "settings"]:
                if key in data: gh[key] = data[key]
            return {"status": "success", "greenhouse": gh}
    return {"status": "error", "message": "Greenhouse not found"}, 404

from flask import send_file
import io
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors

@app.route("/export-experiment-report-pdf/<int:exp_id>")
def export_experiment_report_pdf(exp_id):
    exp = next((e for e in experiments if e["id"] == exp_id), None)
    if not exp:
        return {"status": "error", "message": "Experiment not found"}, 404

    # سجل الخط العربي (مثلاً Amiri)
    pdfmetrics.registerFont(TTFont('Amiri', 'Amiri-Regular.ttf'))

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=36, leftMargin=36, topMargin=36, bottomMargin=36)
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Arabic', fontName='Amiri', fontSize=13, leading=18, rightIndent=0, alignment=2))
    styles.add(ParagraphStyle(name='ArabicTitle', fontName='Amiri', fontSize=17, leading=22, alignment=2, spaceAfter=12))

    elements = []

    # عنوان التقرير
    elements.append(Paragraph(f"تقرير التجربة البحثية رقم {exp['id']}", styles['ArabicTitle']))
    elements.append(Spacer(1, 12))

    # جدول التفاصيل الأساسية
    details = [
        ["الاسم", exp['name']],
        ["النبات", exp['plant']],
        ["عدد النباتات", exp.get('plantCount', '-')],
        ["تاريخ البداية", exp.get('start_time', '-')],
        ["تاريخ النهاية", exp.get('end_time', '-')],
        ["النماذج المستخدمة", str(exp.get('models', {}))],
        ["الملاحظات", " | ".join(exp.get('notes', [])) if isinstance(exp.get('notes'), list) else exp.get('notes', '')],
    ]
    table = Table(details, colWidths=[110, 340], hAlign='RIGHT')
    table.setStyle(TableStyle([
        ('FONTNAME', (0,0), (-1,-1), 'Amiri'),
        ('FONTSIZE', (0,0), (-1,-1), 12),
        ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
        ('BACKGROUND', (0,0), (0,-1), colors.whitesmoke),
        ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
    ]))
    elements.append(table)
    elements.append(Spacer(1, 18))

    # مؤشرات المردود
    elements.append(Paragraph("مؤشرات المردود:", styles['Arabic']))
    yields = exp.get("final_yield", [])
    if yields:
        yield_data = [["المؤشر", "القيمة", "التاريخ", "ملاحظات"]]
        for y in yields:
            yield_data.append([
                y.get("label", y.get("metric", "")),
                y.get("value", ""),
                y.get("date", ""),
                y.get("notes", "")
            ])
        yield_table = Table(yield_data, colWidths=[110, 80, 110, 150], hAlign='RIGHT')
        yield_table.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), 'Amiri'),
            ('FONTSIZE', (0,0), (-1,-1), 11),
            ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
            ('BACKGROUND', (0,0), (0,0), colors.lightblue),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(yield_table)
    else:
        elements.append(Paragraph("لا توجد مؤشرات مردود.", styles['Arabic']))
    elements.append(Spacer(1, 18))

    # سجل الأحداث
    elements.append(Paragraph("سجل الأحداث:", styles['Arabic']))
    events = exp.get("events", [])
    if events:
        event_data = [["الوقت", "الوصف"]]
        for ev in events:
            t = ev.get("time", "-")
            desc = []
            if "device" in ev:
                desc.append(f"جهاز: {ev['device']} - أمر: {ev['action']}")
            if "actions" in ev:
                desc.append(f"إجراء ذكي: {ev['actions']}")
            if "notes" in ev:
                desc.append(f"ملاحظات: {ev['notes']}")
            event_data.append([t, " | ".join(desc)])
        event_table = Table(event_data, colWidths=[120, 340], hAlign='RIGHT')
        event_table.setStyle(TableStyle([
            ('FONTNAME', (0,0), (-1,-1), 'Amiri'),
            ('FONTSIZE', (0,0), (-1,-1), 10),
            ('ALIGN', (0,0), (-1,-1), 'RIGHT'),
            ('BACKGROUND', (0,0), (0,0), colors.lightgrey),
            ('GRID', (0,0), (-1,-1), 0.5, colors.grey),
        ]))
        elements.append(event_table)
    else:
        elements.append(Paragraph("لا توجد أحداث.", styles['Arabic']))

    doc.build(elements)
    buffer.seek(0)
    return send_file(buffer, as_attachment=True, download_name=f"experiment_{exp_id}_report.pdf", mimetype="application/pdf")

# --- أتمتة الري بناءً على الرطوبة ---
def automation_loop():
    import pandas as pd
    while True:
        for plant in ["tomato", "cucumber", "pepper"]:
            csv_path = f"data/raw/{plant}_live.csv"
            if not os.path.exists(csv_path):
                continue
            try:
                df = pd.read_csv(csv_path)
            except pd.errors.EmptyDataError:
                continue
            if df.empty:
                continue
            last = df.iloc[-1]
            try:
                humidity = float(last.get("humidity", 100))
            except Exception:
                humidity = 100

            # فقط إذا كان الوضع "auto"
            if device_modes[plant]["pump"] == "auto":
                if humidity < 30:
                    if not device_states[plant]["pump"]:
                        device_states[plant]["pump"] = True
                        event_log.append({
                            "time": datetime.now().isoformat(),
                            "plant": plant,
                            "device": "pump",
                            "action": "on (auto)"
                        })
                        print(f"تشغيل الري تلقائيًا للنبتة {plant} (الرطوبة منخفضة)")
                        send_alert("user1", f"الرطوبة منخفضة جدًا في {plant}!")  # ← أضف هذا هنا
                else:
                    if device_states[plant]["pump"]:
                        device_states[plant]["pump"] = False
                        event_log.append({
                            "time": datetime.now().isoformat(),
                            "plant": plant,
                            "device": "pump",
                            "action": "off (auto)"
                        })
                        print(f"إيقاف الري تلقائيًا للنبتة {plant} (الرطوبة طبيعية)")
        time.sleep(10)


# شغل الأتمتة في خيط منفصل عند بدء السيرفر
threading.Thread(target=automation_loop, daemon=True).start()

# 1. استقبال البيانات من ESP32 وحفظها في ملف real
@app.route("/sensor-data", methods=["POST"])
def add_sensor_data_final():
    data = request.get_json()
    plant = data.get("plant", "tomato")
    csv_path = f"data/raw/{plant}_real.csv" 
    
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    
    df_new = pd.DataFrame([{
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "temperature": data.get("temperature"),
        "humidity": data.get("humidity"),
        "ph_level": data.get("ph_level"),
        "light_intensity": data.get("light_intensity")
    }])
    
    file_exists = os.path.isfile(csv_path)
    df_new.to_csv(csv_path, mode='a', header=not file_exists, index=False)
    return jsonify({"status": "success"}), 200

# 2. قراءة آخر بيانات حقيقية للواجهة الحقيقية فقط
@app.route("/latest-sensor-data")
def get_latest_sensor_data_final():
    plant = request.args.get("plant", "tomato")
    csv_path = f"data/raw/{plant}_real.csv" 
    
    if not os.path.exists(csv_path):
        return jsonify({"temperature": 0, "humidity": 0, "ph_level": 0, "light_intensity": 0})
    
    try:
        df = pd.read_csv(csv_path)
        return jsonify(df.iloc[-1].to_dict())
    except:
        return jsonify({"temperature": 0, "humidity": 0, "ph_level": 0, "light_intensity": 0})
    
if __name__ == "__main__":
    app.run(host='0.0.0.0', debug=True, port=5000)
