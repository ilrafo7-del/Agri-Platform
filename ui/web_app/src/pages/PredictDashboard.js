import React, { useState, useRef, useEffect } from "react";

const ALL_TASK_MODELS = {
  env: [
    { name: "random_forest", label: "غابة عشوائية" },
    { name: "linear", label: "انحدار خطي" },
    { name: "neural_network", label: "الشبكة العصبية" },
    { name: "decision_tree", label: "شجرة القرار" },
  ],
  disease: [
    { name: "mobilenet", label: "MobileNet" },
    { name: "resnet", label: "ResNet" },
    { name: "vgg", label: "VGG" },
    { name: "simple_cnn", label: "شبكة CNN بسيطة" }
  ],
  sensors: [
    { name: "random_forest", label: "غابة عشوائية" },
    { name: "svm", label: "SVM" },
    { name: "baseline", label: "دالة تجريبية" }
  ],
  fault: [
    { name: "random_forest", label: "غابة عشوائية" },
    { name: "svm", label: "SVM" },
    { name: "baseline", label: "دالة تجريبية" }
  ],
  growth: [
    { name: "mobilenet", label: "MobileNet" },
    { name: "resnet", label: "ResNet" },
    { name: "vgg", label: "VGG" },
    { name: "simple_cnn", label: "شبكة CNN بسيطة" }
  ]
};
const TASK_LABELS = {
  env: "توقع الظروف البيئية المثلى",
  disease: "كشف الأمراض",
  sensors: "تحليل القيم الحية",
  fault: "كشف الأعطال",
  growth: "كشف مرحلة النمو"
};

function PredictDashboard({ sensorSource, setSensorSource, updatesEnabled, experimentId }) {
  const [plant, setPlant] = useState("tomato");
  const [windowMinutes, setWindowMinutes] = useState(15);
  const [status, setStatus] = useState("");
  const [decision, setDecision] = useState(null);
  const [image, setImage] = useState(null);

  const [trainedModels, setTrainedModels] = useState({
    env: [], disease: [], sensors: [], fault: [], growth: []
  });
  const [selectedModels, setSelectedModels] = useState({});
  const [thermalModel, setThermalModel] = useState("thermal");
  const [thermalParams, setThermalParams] = useState({ Q_in: 80, Q_loss: 40, C: 1100, dt: 1800 });
  const [showThermalHelp, setShowThermalHelp] = useState(false);

  const videoRef = useRef();

  useEffect(() => {
    fetch("http://127.0.0.1:5000/list-trained-models")
      .then(res => res.json())
      .then(data => {
        setTrainedModels(data);
        // اختر أول نموذج متوفر افتراضيًا لكل مهمة (وللظروف المثلى اختر أول نموذج للنبتة المختارة)
        let sel = {};
        Object.keys(ALL_TASK_MODELS).forEach(task => {
          if (task === "env") {
            const envForPlant = data.env.filter(m => m.plant === plant);
            sel.env = envForPlant[0]?.name || "";
          } else {
            sel[task] = ALL_TASK_MODELS[task][0]?.name || "";
          }
        });
        setSelectedModels(sel);
      });
  }, [plant]);

  // التقاط صورة
  const handleCapture = () => {
    const canvas = document.createElement("canvas");
    canvas.width = 320;
    canvas.height = 240;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(videoRef.current, 0, 0, 320, 240);
    canvas.toBlob(blob => setImage(blob), "image/jpeg");
  };

  const [cameraActive, setCameraActive] = useState(false);
  const handleCamera = () => {
    setCameraActive(true);
    navigator.mediaDevices.getUserMedia({ video: true }).then(stream => {
      videoRef.current.srcObject = stream;
    });
  };

  const handlePredict = async (e) => {
    e.preventDefault();
    if (!image) {
      setStatus("يرجى التقاط صورة أولاً.");
      return;
    }
    setStatus("جاري التنبؤ...");
    setDecision(null);

    const formData = new FormData();
    formData.append("sensor_source", sensorSource);
    formData.append("plant", plant);
    formData.append("image", image, "live.jpg");
    formData.append("window_minutes", windowMinutes);
    Object.keys(ALL_TASK_MODELS).forEach(task => {
      if (selectedModels[task]) formData.append(task+"_model", selectedModels[task]);
    });
    formData.append("model_type", thermalModel);
    if (thermalModel === "thermal") {
      formData.append("Q_in", thermalParams.Q_in);
      formData.append("Q_loss", thermalParams.Q_loss);
      formData.append("C", thermalParams.C);
      formData.append("dt", thermalParams.dt);
    }
    if (experimentId) {
      formData.append("experiment_id", experimentId);
    }
    const res = await fetch("http://127.0.0.1:5000/smart-decision", { method: "POST", body: formData });
    const data = await res.json();
    setDecision(data);
    setStatus("");
  };

  const handleThermalParam = (e) => {
    const { name, value } = e.target;
    setThermalParams(p => ({ ...p, [name]: Number(value) }));
  };

  function getModelInfo(task, name) {
    if (task === "env") {
      return trainedModels.env.find(m => m.name === name && m.plant === plant);
    }
    return trainedModels[task]?.find(m => m.name === name);
  }

  // قائمة نماذج الظروف المثلى للنبتة المختارة فقط
  const envModelsForPlant = trainedModels.env.filter(m => m.plant === plant);

  return (
    <div style={{minHeight: "100vh", background: "#f6f8fa", padding: 32}}>
      <div style={{maxWidth: 1050, margin: "32px auto", background: "#fff", borderRadius: 14, boxShadow: "0 2px 12px #0001", padding: 28}}>
        <div style={{textAlign: "center", fontSize: "1.4rem", marginBottom: 18, color: "#1a237e", fontWeight: "bold"}}>
          🔮 منصة التنبؤ الذكي - اختر نموذج كل مهمة
        </div>
        <form onSubmit={handlePredict} style={{direction: "rtl", textAlign: "right"}}>
          <div style={{display: "flex", gap: 18, flexWrap: "wrap", alignItems: "center", marginBottom: 16}}>
            <label>
              النبتة:
              <select value={plant} onChange={e => setPlant(e.target.value)} style={{marginRight: 8}}>
                <option value="tomato">الطماطم 🍅</option>
                <option value="cucumber">الخيار 🥒</option>
                <option value="pepper">الفلفل 🌶️</option>
              </select>
            </label>
            <label>
              مصدر القيم الحية:
              <select value={sensorSource} onChange={e => setSensorSource(e.target.value)} style={{marginRight: 8}}>
                <option value="real">المستشعرات الحقيقية</option>
                <option value="sim">المحاكاة الافتراضية</option>
              </select>
            </label>
            <label>
              نافذة التحليل (دقائق):
              <input type="number" min={5} max={60} value={windowMinutes}
                onChange={e => setWindowMinutes(Number(e.target.value))}
                style={{marginRight: 8, width: 60}} />
            </label>
          </div>

          {/* قائمة النماذج لكل مهمة */}
          <div style={{margin: "20px 0", padding: 16, background: "#f5f7fa", borderRadius: 10, border: "1px solid #e3e3e3"}}>
            {/* الظروف المثلى: فقط للنبتة المختارة */}
            <div style={{margin: "13px 0"}}>
              <label style={{fontWeight: "bold", fontSize: "1.06rem"}}>
                {TASK_LABELS.env}:
                <select
                  value={selectedModels.env || ""}
                  onChange={e => setSelectedModels(s => ({...s, env: e.target.value}))}
                  style={{marginRight: 8, fontWeight:"bold"}}
                >
                  {envModelsForPlant.length > 0
                    ? envModelsForPlant.map(opt => (
                        <option key={opt.name} value={opt.name}>
                          {opt.label}
                          {opt.trained
                            ? ` (دقة: ${opt.accuracy !== undefined && opt.accuracy !== null ? (opt.accuracy*100).toFixed(1) + "%" : "--"}, آخر تدريب: ${opt.last_trained || "--"})`
                            : " (لم يتم التدريب بعد)"
                          }
                        </option>
                      ))
                    : <option value="">لا يوجد نموذج متوفر لهذه النبتة</option>
                  }
                </select>
              </label>
            </div>
            {/* باقي المهام */}
            {["disease", "sensors", "fault", "growth"].map(task => (
              <div key={task} style={{margin: "13px 0"}}>
                <label style={{fontWeight: "bold", fontSize: "1.06rem"}}>
                  {TASK_LABELS[task]}:
                  <select
                    value={selectedModels[task] || ""}
                    onChange={e => setSelectedModels(s => ({...s, [task]: e.target.value}))}
                    style={{marginRight: 8, fontWeight:"bold"}}
                  >
                    {ALL_TASK_MODELS[task].map(opt => {
                      const info = getModelInfo(task, opt.name);
                      return (
                        <option key={opt.name} value={opt.name}>
                          {opt.label}
                          {info?.trained
                            ? ` (دقة: ${info.accuracy !== undefined && info.accuracy !== null ? (info.accuracy*100).toFixed(1) + "%" : "--"}, آخر تدريب: ${info.last_trained || "--"})`
                            : " (لم يتم التدريب بعد)"
                          }
                        </option>
                      );
                    })}
                  </select>
                </label>
              </div>
            ))}
          </div>

          {/* قسم النموذج الحراري */}
          <div style={{
            background: "#e3f2fd",
            borderRadius: 10,
            padding: 16,
            margin: "18px 0 16px 0",
            boxShadow: "0 1px 3px #0001"
          }}>
            <div style={{display: "flex", alignItems: "center", gap: 8}}>
              <span style={{fontWeight: "bold", fontSize: "1.07rem"}}>🧮 النموذج الحراري:</span>
              <select value={thermalModel} onChange={e => setThermalModel(e.target.value)}>
                <option value="thermal">النموذج الحراري الرياضي</option>
                <option value="ml">تعلم آلي حراري (قريبًا)</option>
              </select>
              <button type="button" style={{
                border: "none", background: "none", color: "#1976d2", cursor: "pointer", fontSize: 22
              }} onClick={() => setShowThermalHelp(h => !h)}>
                {showThermalHelp ? "✖" : "❓"}
              </button>
            </div>
            {showThermalHelp && (
              <div style={{
                background: "#fffde7", padding: 10, borderRadius: 8, margin: "12px 0 0 0", color: "#555", fontSize: "0.98rem"
              }}>
                <b>ما هو النموذج الحراري الرياضي؟</b><br />
                يحاكي تطور درجة الحرارة بناءً على الطاقة الداخلة (Q_in)، الفقد (Q_loss)، السعة (C)، وزمن التنبؤ (dt).
                غيّر هذه المعاملات لتجربة سيناريوهات مختلفة.
              </div>
            )}
            {thermalModel === "thermal" && (
              <div style={{
                display: "flex",
                gap: 16,
                flexWrap: "wrap",
                marginTop: 12
              }}>
                <label>Q_in (واط): <input type="number" name="Q_in" value={thermalParams.Q_in} onChange={handleThermalParam} style={{width: 60}} /></label>
                <label>Q_loss (واط): <input type="number" name="Q_loss" value={thermalParams.Q_loss} onChange={handleThermalParam} style={{width: 60}} /></label>
                <label>C (جول/°C): <input type="number" name="C" value={thermalParams.C} onChange={handleThermalParam} style={{width: 80}} /></label>
                <label>dt (ثانية): <input type="number" name="dt" value={thermalParams.dt} onChange={handleThermalParam} style={{width: 70}} /></label>
              </div>
            )}
            {thermalModel === "ml" && (
              <div style={{marginTop: 10, color: "#888"}}>نموذج تعلم آلي حراري (سيتم دعمه قريبًا)</div>
            )}
          </div>

          <div style={{marginBottom: 16}}>
            <button type="button" onClick={handleCamera}
              style={{background: "#1976d2", color: "#fff", borderRadius: 8, padding: "8px 24px", marginLeft: 8}}>
              تشغيل الكاميرا
            </button>
            <button type="button" onClick={handleCapture}
              disabled={!cameraActive}
              style={{background: "#388e3c", color: "#fff", borderRadius: 8, padding: "8px 24px"}}>
              التقاط صورة حديثة
            </button>
          </div>
          <video ref={videoRef} autoPlay width={320} height={240}
            style={{marginTop: 12, borderRadius: 8, display: cameraActive ? "block" : "none"}} />
          <div style={{textAlign: "center", marginTop: 16}}>
            <button type="submit" style={{
              background: "#1a237e",
              color: "#fff",
              border: "none",
              borderRadius: 8,
              padding: "10px 32px",
              fontSize: "1.1rem"
            }}>تحليل واتخاذ قرار ذكي</button>
          </div>
        </form>

        {status && <div style={{marginTop: 16, color: "#1976d2", textAlign: "center"}}>{status}</div>}

        {decision && (
          <div style={{marginTop: 24, background: "#e3f2fd", borderRadius: 8, padding: 16}}>
            <b>الإجراءات المقترحة:</b>
            <ul>
              {decision.actions && decision.actions.map((a, i) => <li key={i}>{a}</li>)}
            </ul>
            <div style={{marginTop: 8, color: "#555"}}>
              <b>ملاحظات:</b>
              <ul>
                {decision.notes && decision.notes.map((n, i) => <li key={i}>{n}</li>)}
              </ul>
              <b>تشخيص المرض:</b> {decision.disease} (ثقة: {decision.disease_conf})
              <br />
              <b>الاضطراب:</b> {decision.disorder || "-"}
              <br />
              <b>مرحلة النمو الحالية:</b> {decision.growth_stage || "-"}
              <br />
              <b>إحصاءات القيم الحية (آخر {decision.window_minutes} دقيقة):</b>
              <pre style={{background: "#f9f9f9", borderRadius: 6, padding: 8, fontSize: "0.95rem"}}>
                {JSON.stringify(decision.sensor_stats, null, 2)}
              </pre>
              <b>الظروف المثلى (من النموذج):</b>
              <pre style={{background: "#f9f9f9", borderRadius: 6, padding: 8, fontSize: "0.95rem"}}>
                {JSON.stringify(decision.optimal, null, 2)}
              </pre>
              <b>تحليل الأعطال:</b>
              <pre style={{background: "#f9f9f9", borderRadius: 6, padding: 8, fontSize: "0.95rem"}}>
                {JSON.stringify(decision.fault, null, 2)}
              </pre>
              <b>الفروقات:</b>
              <pre style={{background: "#f9f9f9", borderRadius: 6, padding: 8, fontSize: "0.95rem"}}>
                {JSON.stringify(decision.diffs, null, 2)}
              </pre>
            </div>
            {decision.thermal_prediction && (
              <div style={{marginTop: 12, padding: 8, background: "#fffde7", borderRadius: 6}}>
                <b>توقع النموذج الحراري:</b>
                <ul>
                  <li>
                    درجة الحرارة الحالية: 
                    {decision?.sensor_stats?.temperature_mean != null
                      ? decision.sensor_stats.temperature_mean.toFixed(1) + "°C"
                      : "—"}
                  </li>
                  <li>
                    المثالية: 
                    {decision?.optimal?.temperature != null
                      ? decision.optimal.temperature + "°C"
                      : "—"}
                  </li>
                  <li>
                    التوقع بعد 30 دقيقة: 
                    {decision?.thermal_prediction != null
                      ? <b>{decision.thermal_prediction.toFixed(1)}°C</b>
                      : "—"}
                  </li>
                  <li>سعة حرارية (C): {decision?.C_value ?? "—"}</li>
                  <li>Q_in (واط): {decision?.Q_in ?? "—"}</li>
                  <li>Q_loss (واط): {decision?.Q_loss ?? "—"}</li>
                  <li>dt (ثانية): {decision?.dt ?? "—"}</li>
                </ul>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export default PredictDashboard;
