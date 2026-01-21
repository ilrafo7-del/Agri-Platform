import React, { useState, useEffect } from "react";

// نافذة منبثقة لإضافة بيت محمي
function Modal({ open, onClose, children }) {
  if (!open) return null;
  return (
    <div style={{
      position: "fixed", top: 0, left: 0, width: "100vw", height: "100vh",
      background: "rgba(0,0,0,0.25)", zIndex: 1000, display: "flex", alignItems: "center", justifyContent: "center"
    }}>
      <div style={{
        background: "#fff", padding: 28, borderRadius: 12,
        boxShadow: "0 4px 32px #0005", minWidth: 340, maxWidth: 420, position: "relative"
      }}>
        <button onClick={onClose} style={{
          position: "absolute", left: 12, top: 12, fontSize: 22, background: "none", border: "none", color: "#1976d2", cursor: "pointer"
        }}>×</button>
        {children}
      </div>
    </div>
  );
}

// Tooltip صغير
function Tooltip({ text }) {
  const [show, setShow] = useState(false);
  return (
    <span
      style={{ cursor: "pointer", color: "#1976d2", marginRight: 4, position: "relative" }}
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
      tabIndex={0}
      onFocus={() => setShow(true)}
      onBlur={() => setShow(false)}
      aria-label={text}
    >ⓘ
      {show && (
        <span
          style={{
            position: "absolute", right: 0, top: 28, zIndex: 99,
            background: "#fff", color: "#444", border: "1px solid #1976d2",
            borderRadius: 8, padding: "8px 13px", fontSize: "0.97rem",
            whiteSpace: "pre-line", boxShadow: "0 1px 6px #0001", minWidth: 180
          }}
        >
          {text}
        </span>
      )}
    </span>
  );
}

const PLANTS = [
  { value: "tomato", label: "الطماطم 🍅" },
  { value: "cucumber", label: "الخيار 🥒" },
  { value: "pepper", label: "الفلفل 🌶️" }
];

const YIELD_METRICS = [
  { value: "yield_weight", label: "وزن المحصول (كجم)" },
  { value: "yield_count", label: "عدد الثمار" },
  { value: "growth_rate", label: "معدل النمو (سم/يوم)" },
  { value: "faults_count", label: "عدد الأعطال" }
];

const ALL_MODELS = {
  env: [
    { name: "random_forest", label: "غابة عشوائية" },
    { name: "linear", label: "انحدار خطي" },
    { name: "neural_network", label: "شبكة عصبية" }
  ],
  disease: [
    { name: "mobilenet", label: "MobileNet" },
    { name: "resnet", label: "ResNet" },
    { name: "vgg", label: "VGG" }
  ],
  fault: [
    { name: "random_forest", label: "غابة عشوائية" },
    { name: "svm", label: "SVM" },
    { name: "baseline", label: "دالة تجريبية" }
  ],
  growth: [
    { name: "mobilenet", label: "MobileNet" },
    { name: "resnet", label: "ResNet" },
    { name: "vgg", label: "VGG" }
  ]
};

// حقل مع Tooltip
function Field({ label, children, tooltip }) {
  return (
    <label style={{ display: "flex", alignItems: "center", gap: 6, margin: "6px 0", direction: "rtl", minWidth: 160 }}>
      {label}
      {tooltip && <Tooltip text={tooltip} />}
      {children}
    </label>
  );
}

export default function ExperimentsManager({ experimentId, setExperimentId }) {
  // ----- البيوت المحمية -----
  const [greenhouses, setGreenhouses] = useState([]);
  const [showGHModal, setShowGHModal] = useState(false);
  const [newGH, setNewGH] = useState({ name: "", location: "", settings: "" });
  const [editingGH, setEditingGH] = useState(null); // حالة للبيت المحمي الجاري تعديله
  // --------------------------
  const [experiments, setExperiments] = useState([]);
  const [activeExpId, setActiveExpId] = useState(null);
  const [status, setStatus] = useState("");
  const [yieldEntry, setYieldEntry] = useState({ metric: YIELD_METRICS[0].value, value: "" });
  const [finalNotes, setFinalNotes] = useState("");
  const [editMode, setEditMode] = useState(false);
  const [editExp, setEditExp] = useState(null);

  // إعدادات تجربة جديدة
  const [newExp, setNewExp] = useState({
    name: "",
    plant: "tomato",
    plantCount: 20,
    models: { env: "random_forest", disease: "mobilenet", fault: "random_forest", growth: "mobilenet" },
    notes: "",
    location_type: "simulation",
    location_id: null
  });

  // جلب البيوت المحمية والتجارب
  const loadGreenhouses = () => {
    fetch("http://127.0.0.1:5000/list-greenhouses")
      .then(r => r.json())
      .then(data => setGreenhouses(data.greenhouses || []));
  };
  const loadExperiments = () => {
    fetch("http://127.0.0.1:5000/list-experiments")
      .then(r => r.json())
      .then(data => setExperiments(data.experiments || []));
  };
  useEffect(() => {
    loadGreenhouses();
    loadExperiments();
  }, []);

  // بدء تجربة جديدة
  const handleStartExperiment = () => {
    if (!newExp.name.trim()) return setStatus("أدخل اسم التجربة");
    setStatus("...جاري بدء تجربة جديدة");
    let location_type, location_id;
    if (newExp.location_type === "simulation" || (!newExp.location_id && !greenhouses.length)) {
      location_type = "simulation";
      location_id = null;
    } else {
      location_type = "greenhouse";
      location_id = newExp.location_id;
    }
    fetch("http://127.0.0.1:5000/start-experiment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        ...newExp,
        location_type,
        location_id,
        start_time: new Date().toISOString()
      })
    })
      .then(res => res.json())
      .then(data => {
        if (data.status === "success") {
          setStatus("تم بدء التجربة!");
          setActiveExpId(data.experiment_id);
          setTimeout(loadExperiments, 800);
          setNewExp({ ...newExp, name: "", notes: "" });
        } else {
          setStatus("خطأ: " + (data.message || ""));
        }
      });
  };

  // إنهاء تجربة (تسجيل النهاية)
  const handleEndExperiment = (expId) => {
    fetch("http://127.0.0.1:5000/end-experiment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ experiment_id: expId, end_time: new Date().toISOString() })
    })
      .then(res => res.json())
      .then(data => {
        setStatus(data.status === "success" ? "تم إنهاء التجربة." : data.message);
        setTimeout(loadExperiments, 800);
      });
  };

  // حذف تجربة
  const handleDeleteExperiment = (expId) => {
    if (!window.confirm("هل أنت متأكد أنك تريد حذف هذه التجربة؟ لا يمكن التراجع.")) return;
    fetch("http://127.0.0.1:5000/delete-experiment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ experiment_id: expId })
    })
      .then(res => res.json())
      .then(data => {
        if (data.status === "success") {
          setStatus("تم حذف التجربة.");
          setActiveExpId(null);
          setEditMode(false);
          setTimeout(loadExperiments, 500);
        } else {
          setStatus(data.message);
        }
      });
  };

  // حفظ التعديل
  const handleUpdateExperiment = (exp) => {
    fetch("http://127.0.0.1:5000/update-experiment", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ experiment_id: exp.id, ...exp })
    })
      .then(res => res.json())
      .then(data => {
        if (data.status === "success") {
          setStatus("تم تعديل بيانات التجربة.");
          setEditMode(false);
          setTimeout(loadExperiments, 700);
        } else {
          setStatus(data.message);
        }
      });
  };

  const handleUpdateGreenhouse = (gh) => {
    fetch("http://127.0.0.1:5000/update-greenhouse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(gh)
    })
      .then(res => res.json())
      .then(data => {
        setStatus(data.status === "success" ? "تم تعديل البيت المحمي." : data.message);
        setEditingGH(null);
        setTimeout(loadGreenhouses, 600);
      });
  };

  const handleDeleteGreenhouse = (id) => {
    if (!window.confirm("هل أنت متأكد من حذف هذا البيت المحمي؟")) return;
    fetch("http://127.0.0.1:5000/delete-greenhouse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id })
    })
      .then(res => res.json())
      .then(data => {
        setStatus(data.status === "success" ? "تم حذف البيت المحمي." : data.message);
        setTimeout(loadGreenhouses, 600);
      });
  };

  // إضافة مؤشر مردود
  const handleAddYield = (expId) => {
    if (!yieldEntry.value) return setStatus("أدخل قيمة المؤشر");
    const metricObj = YIELD_METRICS.find(m => m.value === yieldEntry.metric);
    const metricLabel = metricObj ? metricObj.label : yieldEntry.metric;
    fetch("http://127.0.0.1:5000/set-experiment-yield", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        experiment_id: expId,
        final_yield: `${yieldEntry.metric}:${yieldEntry.value}`,
        yield_metric_label: metricLabel,
        notes: finalNotes,
        date: new Date().toISOString()
      })
    })
      .then(res => res.json())
      .then(data => {
        setStatus(data.status === "success" ? "تم حفظ المؤشر." : data.message);
        setYieldEntry({ metric: YIELD_METRICS[0].value, value: "" });
        setFinalNotes("");
        setTimeout(loadExperiments, 800);
      });
  };

  // إضافة بيت محمي جديد
  const handleAddGreenhouse = (e) => {
    e.preventDefault();
    if (!newGH.name.trim()) {
      setStatus("يرجى إدخال اسم للبيت المحمي");
      return;
    }
    fetch("http://127.0.0.1:5000/add-greenhouse", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(newGH)
    })
      .then(res => res.json())
      .then(data => {
        if (data.status === "success") {
          setStatus("تمت إضافة البيت المحمي بنجاح");
          setShowGHModal(false);
          setNewGH({ name: "", location: "", settings: "" });
          setTimeout(loadGreenhouses, 600);
        } else {
          setStatus(data.message || "تعذر الإضافة");
        }
      });
  };

  // حساب مدة التجربة
  function getDuration(start, end) {
    if (!start) return "-";
    let startD = new Date(start);
    let endD = end ? new Date(end) : new Date();
    let diff = Math.abs(endD - startD) / 1000;
    let days = Math.floor(diff / 86400);
    let hours = Math.floor((diff % 86400) / 3600);
    let mins = Math.floor((diff % 3600) / 60);
    let result = [];
    if (days) result.push(days + " يوم");
    if (hours) result.push(hours + " ساعة");
    if (mins) result.push(mins + " دقيقة");
    return result.join(" ");
  }

  const activeExp = experiments.find(e => e.id === Number(activeExpId));

  // عرض مؤشرات المردود
  function renderYieldList(exp) {
    let yields = Array.isArray(exp.final_yield) ? exp.final_yield : [];
    return (
      <ul style={{ padding: "0 22px", margin: 0 }}>
        {yields.map((y, i) =>
          <li key={i} style={{ margin: "4px 0", color: "#388e3c" }}>
            <b>{y.label || y.metric}:</b> {y.value} <span style={{color:"#aaa"}}>{y.date && ("(" + new Date(y.date).toLocaleDateString() + ")")}</span>
          </li>
        )}
        {yields.length === 0 && <li style={{ color: "#aaa" }}>لا توجد مؤشرات مردود مسجلة بعد.</li>}
      </ul>
    );
  }

  // اسم الموقع حسب النوع
  function getLocationLabel(exp) {
    if (exp.location_type === "simulation" || !exp.location_type)
      return "محاكاة افتراضية";
    const g = greenhouses.find(g => String(g.id) === String(exp.location_id));
    return g ? g.name : "بيت محمي";
  }

  return (
    <div style={{ minHeight: "100vh", background: "#f6f8fa", padding: 24, direction: "rtl" }}>
      <div style={{ maxWidth: 1100, margin: "32px auto", background: "#fff", borderRadius: 16, boxShadow: "0 2px 12px #0001", padding: 32 }}>
        <div style={{ textAlign: "center" }}>
          <h2 style={{ color: "#1976d2", marginBottom: 8, fontWeight: "bold" }}>🧪 إدارة التجارب البحثية</h2>
        </div>

        {/* إضافة تجربة جديدة */}
        <div style={{ background: "#e3f2fd", borderRadius: 10, padding: 22, margin: "24px 0 36px 0", boxShadow: "0 1px 6px #0001" }}>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 16, alignItems: "center", direction: "rtl" }}>
            <Field label="اسم التجربة:" tooltip="اسم يميز هذه التجربة ويمكنك استخدامه لاحقًا للرجوع إليها.">
              <input type="text" value={newExp.name} onChange={e => setNewExp(exp => ({ ...exp, name: e.target.value }))} style={{ borderRadius: 8, border: "1px solid #bbb", padding: "7px 11px", minWidth: 90, fontSize: "1.05rem" }} />
            </Field>
            <Field label="نوع النبات:" tooltip="حدد نوع النبات الذي ستجري عليه التجربة.">
              <select value={newExp.plant} onChange={e => setNewExp(exp => ({ ...exp, plant: e.target.value }))}>
                {PLANTS.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
              </select>
            </Field>
            <Field label="عدد النباتات:" tooltip="عدد النباتات المشاركة في التجربة.">
              <input type="number" min={1} value={newExp.plantCount} onChange={e => setNewExp(exp => ({ ...exp, plantCount: Number(e.target.value) }))} style={{ width: 60 }} />
            </Field>
            <Field label="موقع التجربة:" tooltip="اختر إذا كانت التجربة في محاكاة افتراضية أو بيت محمي حقيقي.">
              <select
                value={newExp.location_type === "simulation" ? "simulation" : newExp.location_id || "simulation"}
                onChange={e => {
                  if (e.target.value === "simulation") {
                    setNewExp(exp => ({ ...exp, location_type: "simulation", location_id: null }));
                  } else {
                    setNewExp(exp => ({ ...exp, location_type: "greenhouse", location_id: e.target.value }));
                  }
                }}
                style={{ minWidth: 140 }}
              >
                <option value="simulation">محاكاة افتراضية</option>
                {greenhouses.map(g => (
                  <option value={g.id} key={g.id}>{g.name}</option>
                ))}
              </select>
              <button type="button" onClick={() => setShowGHModal(true)} style={{
                marginRight: 8, border: "none", background: "#8bc34a", color: "#fff", borderRadius: 6, padding: "3px 13px", cursor: "pointer", fontWeight: "bold"
              }}>+ إضافة بيت محمي</button>
            </Field>
            {/* النماذج */}
            {["env", "disease", "fault", "growth"].map(task => (
              <Field key={task} label={`نموذج ${task}:`} tooltip={`اختر نموذج الذكاء الاصطناعي لمهمة ${task}.`}>
                <select value={newExp.models[task]} onChange={e => setNewExp(exp => ({ ...exp, models: { ...exp.models, [task]: e.target.value } }))}>
                  {ALL_MODELS[task].map(m => <option key={m.name} value={m.name}>{m.label}</option>)}
                </select>
              </Field>
            ))}
            <input type="text" placeholder="ملاحظات إضافية" value={newExp.notes} onChange={e => setNewExp(exp => ({ ...exp, notes: e.target.value }))} style={{ marginTop: 6, minWidth: 180, borderRadius: 8, border: "1px solid #bbb", padding: "6px 10px" }} />
            <button onClick={handleStartExperiment} style={{ background: "#1976d2", color: "#fff", borderRadius: 8, padding: "10px 34px", fontWeight: "bold", marginTop: 10, fontSize: "1.08rem" }}>
              بدء تجربة جديدة
            </button>
          </div>
        </div>

        {/* جدول التجارب */}
        <div style={{ marginBottom: 25 }}>
          <div style={{ fontWeight: "bold", marginBottom: 8, color: "#1a237e" }}>
            قائمة التجارب:
          </div>
          <div style={{ overflowX: "auto" }}>
            <table style={{ width: "100%", background: "#fafbfc", borderRadius: 8, fontSize: "1rem", marginBottom: 10 }}>
              <thead>
                <tr style={{ background: "#e3f2fd" }}>
                  <th>#</th>
                  <th>اسم التجربة</th>
                  <th>النبات</th>
                  <th>الموقع</th>
                  <th>النماذج المختارة</th>
                  <th>تاريخ البداية</th>
                  <th>تاريخ النهاية</th>
                  <th>المدة</th>
                  <th>مؤشرات المردود</th>
                  <th>تفاصيل</th>
                </tr>
              </thead>
              <tbody>
                {experiments.map(exp => (
                  <tr key={exp.id} style={{
                    background: activeExpId === exp.id
                      ? "#c8e6c9"
                      : exp.end_time
                        ? "#e8f5e9"
                        : "#fff"
                  }}>
                    <td>{exp.id}</td>
                    <td>{exp.name}</td>
                    <td>{PLANTS.find(p => p.value === exp.plant)?.label || exp.plant}</td>
                    <td>{getLocationLabel(exp)}</td>
                    <td style={{ fontSize: "0.95rem" }}>
                      {Object.entries(exp.models || {}).map(([k, v]) => <span key={k} style={{ marginRight: 4 }}>{k}: <b>{v}</b> </span>)}
                    </td>
                    <td>{exp.start_time ? new Date(exp.start_time).toLocaleString() : "-"}</td>
                    <td>{exp.end_time ? new Date(exp.end_time).toLocaleString() : "-"}</td>
                    <td>{getDuration(exp.start_time, exp.end_time)}</td>
                    <td>{renderYieldList(exp)}</td>
                    <td>
                      <button onClick={() => {
                        setActiveExpId(exp.id);
                        setEditMode(false);
                        if (setExperimentId) setExperimentId(exp.id);
                      }} style={{ background: activeExpId === exp.id ? "#1976d2" : "#e3f2fd", color: activeExpId === exp.id ? "#fff" : "#1976d2", border: "none", borderRadius: 7, padding: "2px 18px", fontSize: "0.97rem" }}>
                        تفاصيل
                      </button>
                    </td>
                  </tr>
                ))}
                {experiments.length === 0 &&
                  <tr>
                    <td colSpan={10} style={{ textAlign: "center", color: "#aaa" }}>لا توجد تجارب بعد.</td>
                  </tr>
                }
              </tbody>
            </table>
          </div>
        </div>

        {/* تفاصيل تجربة نشطة */}
        {activeExp && (
          <div style={{ background: "#f5f7fa", borderRadius: 12, padding: 22, marginBottom: 18 }}>
            <h3 style={{ color: "#1976d2" }}>تفاصيل التجربة: <span>{activeExp.name}</span></h3>
            {/* وضع التعديل */}
            {editMode ? (
              <div>
                <Field label="اسم التجربة:" tooltip="يمكنك تعديل اسم التجربة.">
                  <input type="text" value={editExp?.name || ""} onChange={e => setEditExp(exp => ({ ...exp, name: e.target.value }))} />
                </Field>
                <Field label="نوع النبات:" tooltip="غير نوع النبات.">
                  <select value={editExp?.plant} onChange={e => setEditExp(exp => ({ ...exp, plant: e.target.value }))}>
                    {PLANTS.map(p => <option key={p.value} value={p.value}>{p.label}</option>)}
                  </select>
                </Field>
                <Field label="عدد النباتات:" tooltip="عدد النباتات المشاركة.">
                  <input type="number" value={editExp?.plantCount || 0} onChange={e => setEditExp(exp => ({ ...exp, plantCount: Number(e.target.value) }))} />
                </Field>
                <Field label="الموقع:">
                  <select
                    value={editExp?.location_type === "simulation" ? "simulation" : editExp?.location_id || "simulation"}
                    onChange={e => {
                      if (e.target.value === "simulation") {
                        setEditExp(exp => ({ ...exp, location_type: "simulation", location_id: null }));
                      } else {
                        setEditExp(exp => ({ ...exp, location_type: "greenhouse", location_id: e.target.value }));
                      }
                    }}
                  >
                    <option value="simulation">محاكاة افتراضية</option>
                    {greenhouses.map(g => (
                      <option value={g.id} key={g.id}>{g.name}</option>
                    ))}
                  </select>
                </Field>
                {["env", "disease", "fault", "growth"].map(task => (
                  <Field key={task} label={`نموذج ${task}:`}>
                    <select value={editExp?.models[task]} onChange={e => setEditExp(exp => ({ ...exp, models: { ...exp.models, [task]: e.target.value } }))}>
                      {ALL_MODELS[task].map(m => <option key={m.name} value={m.name}>{m.label}</option>)}
                    </select>
                  </Field>
                ))}
                <Field label="ملاحظات:">
                  <input type="text" value={editExp?.notes || ""} onChange={e => setEditExp(exp => ({ ...exp, notes: e.target.value }))} />
                </Field>
                <button
                  onClick={() => handleUpdateExperiment(editExp)}
                  style={{ background: "#388e3c", color: "#fff", borderRadius: 7, padding: "6px 18px", marginRight: 8 }}>
                  حفظ التعديل
                </button>
                <button
                  onClick={() => setEditMode(false)}
                  style={{ background: "#aaa", color: "#333", borderRadius: 7, padding: "6px 18px" }}>
                  إلغاء
                </button>
              </div>
            ) : (
              <>
                <div style={{ marginBottom: 8 }}>
                  <b>النبات:</b> {PLANTS.find(p => p.value === activeExp.plant)?.label || activeExp.plant}
                  {" | "}
                  <b>عدد النباتات:</b> {activeExp.plantCount}
                  {" | "}
                  <b>الموقع:</b> {getLocationLabel(activeExp)}
                </div>
                <div><b>تاريخ البداية:</b> {activeExp.start_time ? new Date(activeExp.start_time).toLocaleString() : "-"}</div>
                <div><b>تاريخ النهاية:</b> {activeExp.end_time ? new Date(activeExp.end_time).toLocaleString() : "-"}</div>
                <div><b>المدة:</b> {getDuration(activeExp.start_time, activeExp.end_time)}</div>
                <div><b>النماذج المستخدمة:</b> {Object.entries(activeExp.models || {}).map(([k, v]) => <span key={k}>{k}: <b>{v}</b> </span>)}</div>
                <div><b>الملاحظات:</b> {Array.isArray(activeExp.notes) ? activeExp.notes.join(" | ") : (activeExp.notes || <span style={{ color: "#aaa" }}>لا توجد ملاحظات</span>)}</div>
                <div><b>مؤشرات المردود المسجلة:</b> {renderYieldList(activeExp)}</div>
              </>
            )}

            {/* أزرار التحكم */}
            <div style={{marginTop: 16, display: "flex", gap: 9}}>
              {!editMode && (
                <button
                  onClick={() => { setEditMode(true); setEditExp({ ...activeExp }); }}
                  style={{
                    background: "#fbc02d",
                    color: "#333",
                    borderRadius: 7,
                    padding: "6px 18px",
                    fontSize: "1rem"
                  }}
                >
                  تعديل التجربة
                </button>
              )}
              {!activeExp.end_time && !editMode &&
                <button onClick={() => handleEndExperiment(activeExp.id)} style={{ background: "#b71c1c", color: "#fff", borderRadius: 7, padding: "6px 18px", fontSize: "1rem" }}>
                  إنهاء التجربة
                </button>
              }
              <button
                onClick={() => handleDeleteExperiment(activeExp.id)}
                style={{
                  background: "#d32f2f",
                  color: "#fff",
                  borderRadius: 7,
                  padding: "6px 18px",
                  fontSize: "1rem"
                }}
              >
                حذف التجربة
              </button>
              <button onClick={() => setActiveExpId(null)} style={{ background: "#b0bec5", color: "#333", borderRadius: 7, padding: "5px 18px", fontSize: "1rem" }}>
                إغلاق
              </button>
              <button
                onClick={() => {
                  window.open(`http://127.0.0.1:5000/export-experiment-report-pdf/${activeExp.id}`, "_blank");
                }}
                style={{
                  background: "#388e3c",
                  color: "#fff",
                  borderRadius: 7,
                  padding: "6px 18px",
                  fontSize: "1rem"
                }}
              >
                تصدير تقرير PDF
              </button>
            </div>

            {/* إضافة مؤشر مردود */}
            {!editMode && (
              <div style={{ marginTop: 16 }}>
                <b>إضافة مؤشر مردود جديد:</b>
                <div style={{ display: "flex", gap: 8, alignItems: "center", margin: "6px 0" }}>
                  <select value={yieldEntry.metric} onChange={e => setYieldEntry(entry => ({ ...entry, metric: e.target.value }))} style={{ minWidth: 120 }}>
                    {YIELD_METRICS.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
                  </select>
                  <input type="text" style={{ width: 70 }} placeholder="القيمة" value={yieldEntry.value} onChange={e => setYieldEntry(entry => ({ ...entry, value: e.target.value }))} />
                  <button onClick={() => handleAddYield(activeExp.id)} style={{ background: "#388e3c", color: "#fff", borderRadius: 6, border: "none", padding: "2px 12px" }}>
                    إضافة
                  </button>
                  <input type="text" placeholder="ملاحظات" value={finalNotes} onChange={e => setFinalNotes(e.target.value)} style={{ minWidth: 120, borderRadius: 8, border: "1px solid #bbb", padding: "4px 8px" }} />
                </div>
              </div>
            )}

            {/* سجل الأحداث لهذه التجربة */}
            {activeExp.events && activeExp.events.length > 0 && (
              <div style={{ marginTop: 24, background: "#e3f2fd", borderRadius: 10, padding: 16 }}>
                <h4 style={{color:"#1976d2", marginBottom: 10}}>📜 سجل الأحداث لهذه التجربة</h4>
                <ul style={{maxHeight: 210, overflowY: "auto", direction: "ltr", background: "#fff", borderRadius: 7, padding: 12}}>
                  {activeExp.events.slice(-20).reverse().map((ev, i) => (
                    <li key={i} style={{marginBottom: 8, color: "#333", fontSize: "0.97rem"}}>
                      <span style={{color: "#1976d2", fontWeight: "bold"}}>{new Date(ev.time).toLocaleString()}:</span>
                      {ev.device && (
                        <> جهاز: <b>{ev.device}</b> - أمر: <b>{ev.action}</b> </>
                      )}
                      {ev.actions && (
                        <> | إجراء ذكي: <b>{Array.isArray(ev.actions) ? ev.actions.join("، ") : ev.actions}</b> </>
                      )}
                      {ev.notes && (
                        <> | ملاحظات: <span style={{color:"#666"}}>{Array.isArray(ev.notes) ? ev.notes.join(" | ") : ev.notes}</span> </>
                      )}
                      {/* snapshot القيم البيئية */}
                      {ev.sensor_stats && (
                        <details style={{marginTop: 4}}>
                          <summary style={{cursor: "pointer", color: "#1976d2"}}>📊 القيم البيئية وقت الحدث</summary>
                          <pre style={{background: "#f9f9f9", borderRadius: 6, padding: 8, fontSize: "0.95rem"}}>
                            {JSON.stringify(ev.sensor_stats, null, 2)}
                          </pre>
                        </details>
                      )}
                      {/* snapshot حالة الأجهزة */}
                      {ev.device_status && (
                        <details style={{marginTop: 4}}>
                          <summary style={{cursor: "pointer", color: "#388e3c"}}>⚙️ حالة الأجهزة وقت الحدث</summary>
                          <pre style={{background: "#f9f9f9", borderRadius: 6, padding: 8, fontSize: "0.95rem"}}>
                            {JSON.stringify(ev.device_status, null, 2)}
                          </pre>
                        </details>
                      )}
                    </li>
                  ))}
                </ul>
              </div>
            )}

          </div>
        )}

        {/* نافذة إضافة بيت محمي */}
        <Modal open={showGHModal} onClose={() => { setShowGHModal(false); setEditingGH(null); }}>
          <form onSubmit={handleAddGreenhouse} style={{display: "flex", flexDirection: "column", gap: 14}}>
            <h3 style={{marginBottom: 2, color: "#388e3c"}}>إضافة بيت محمي جديد</h3>
            <label>
              اسم البيت المحمي:
              <input type="text" value={newGH.name} onChange={e => setNewGH(g => ({...g, name: e.target.value}))} required style={{width: "100%", borderRadius: 6, border: "1px solid #bbb", padding: "6px 10px"}} />
            </label>
            <label>
              الموقع الجغرافي (اختياري):
              <input type="text" value={newGH.location} onChange={e => setNewGH(g => ({...g, location: e.target.value}))} style={{width: "100%", borderRadius: 6, border: "1px solid #bbb", padding: "6px 10px"}} />
            </label>
            <label>
              إعدادات أو ملاحظات (اختياري):
              <input type="text" value={newGH.settings} onChange={e => setNewGH(g => ({...g, settings: e.target.value}))} style={{width: "100%", borderRadius: 6, border: "1px solid #bbb", padding: "6px 10px"}} />
            </label>
            <button type="submit" style={{background: "#388e3c", color: "#fff", border: "none", borderRadius: 7, padding: "9px 0", marginTop: 6}}>إضافة</button>
          </form>
          <hr style={{margin: "18px 0"}} />
          <h4 style={{color: "#1976d2"}}>كل البيوت المحمية:</h4>
          {greenhouses.length === 0 && <div style={{color: "#888"}}>لا توجد بيوت محمية بعد.</div>}
          {greenhouses.map(g => (
            <div key={g.id} style={{background: "#f1f8e9", margin: "7px 0", borderRadius: 8, padding: 9, position: "relative"}}>
              {editingGH && editingGH.id === g.id ? (
                <form onSubmit={e => {e.preventDefault(); handleUpdateGreenhouse(editingGH);}} style={{display: "flex", flexDirection: "column", gap: 6}}>
                  <input value={editingGH.name} onChange={e => setEditingGH(gh => ({...gh, name: e.target.value}))} style={{borderRadius:6, border:"1px solid #bbb", padding:"3px 7px"}}/>
                  <input value={editingGH.location} onChange={e => setEditingGH(gh => ({...gh, location: e.target.value}))} style={{borderRadius:6, border:"1px solid #bbb", padding:"3px 7px"}}/>
                  <input value={editingGH.settings} onChange={e => setEditingGH(gh => ({...gh, settings: e.target.value}))} style={{borderRadius:6, border:"1px solid #bbb", padding:"3px 7px"}}/>
                  <div style={{display:"flex", gap:6}}>
                    <button type="submit" style={{background:"#388e3c",color:"#fff",border:"none",borderRadius:6,padding:"3px 13px"}}>حفظ</button>
                    <button type="button" onClick={()=>setEditingGH(null)} style={{background:"#aaa",color:"#333",border:"none",borderRadius:6,padding:"3px 13px"}}>إلغاء</button>
                  </div>
                </form>
              ) : (
                <>
                  <b>{g.name}</b> <span style={{color:"#888"}}>({g.location})</span>
                  <div style={{fontSize:"0.97em", color:"#666"}}>{g.settings}</div>
                  <button onClick={() => setEditingGH(g)} style={{
                    position:"absolute", left:48, top:8, background:"#fbc02d", color:"#333", border:"none", borderRadius:6, padding:"2px 11px", fontSize:"0.95em"
                  }}>تعديل</button>
                  <button onClick={() => handleDeleteGreenhouse(g.id)} style={{
                    position:"absolute", left:6, top:8, background:"#d32f2f", color:"#fff", border:"none", borderRadius:6, padding:"2px 11px", fontSize:"0.95em"
                  }}>حذف</button>
                </>
              )}
            </div>
          ))}
        </Modal>
        {status && <div style={{ color: "#1976d2", marginTop: 18, textAlign: "center" }}>{status}</div>}
      </div>
    </div>
  );
}
