import React, { useState, useEffect } from "react";

const defaultSettings = {
  plant: "tomato",
  interval: 60,
  temperature_min: 22,
  temperature_max: 32,
  humidity_min: 40,
  humidity_max: 80,
  ph_min: 6.0,
  ph_max: 7.0,
  light_min: 300,
  light_max: 400
};

function LiveDataSimulatorControl() {
  const [simSettings, setSimSettings] = useState(defaultSettings);
  const [simStatus, setSimStatus] = useState("");
  const [simActive, setSimActive] = useState(false);
  const [sensorRows, setSensorRows] = useState([]);
  const [loading, setLoading] = useState(false);

  // جلب كل القيم عند تحميل الصفحة أو تغيير النبتة
  const fetchAllRows = () => {
    fetch(`http://127.0.0.1:5000/all-sensor-data?plant=${simSettings.plant}`)
      .then(res => res.json())
      .then(data => {
        setSensorRows(data.rows || []);
      });
  };

  useEffect(() => {
    fetch("http://127.0.0.1:5000/current-sim-settings")
      .then(res => res.json())
      .then(data => setSimActive(!!data.running));
    // eslint-disable-next-line
  }, []);

  useEffect(() => {
    fetchAllRows();
    const interval = setInterval(fetchAllRows, 5000);
    return () => clearInterval(interval);
    // eslint-disable-next-line
  }, [simSettings.plant]);

  // زر واحد لتبديل المحاكاة
  const handleToggleSim = async () => {
    setLoading(true);
    if (!simActive) {
      setSimStatus("جاري بدء المحاكاة...");
      const res = await fetch("http://127.0.0.1:5000/start-sensor-simulation", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(simSettings)
      });
      const data = await res.json();
      setSimStatus(data.message);
      if (data.status === "success") setSimActive(true);
    } else {
      setSimStatus("جاري إيقاف المحاكاة...");
      const res = await fetch("http://127.0.0.1:5000/stop-sensor-simulation", {
        method: "POST"
      });
      const data = await res.json();
      setSimStatus(data.message);
      if (data.status === "success") setSimActive(false);
    }
    setLoading(false);
  };

  const handleChange = e => {
    const { name, value } = e.target;
    setSimSettings(s => ({
      ...s,
      [name]: name === "plant" ? value : Number(value)
    }));
  };

  // امسح القيم عند تغيير النبتة
  useEffect(() => { setSensorRows([]); }, [simSettings.plant]);

  return (
    <div style={{
      background: "#fff",
      borderRadius: 16,
      boxShadow: "0 2px 12px #0001",
      padding: 28,
      maxWidth: 700,
      margin: "32px auto 24px auto",
      display: "flex",
      flexDirection: "column",
      alignItems: "center"
    }}>
      <div style={{fontWeight: "bold", fontSize: "1.2rem", color: "#1976d2", marginBottom: 16, textAlign: "center"}}>
        🌱 إعدادات محاكاة بيانات المستشعرات الحية
      </div>
      <div style={{
        display: "flex",
        gap: 18,
        flexWrap: "wrap",
        justifyContent: "center",
        marginBottom: 14
      }}>
        <label>النبتة:
          <select name="plant" value={simSettings.plant} onChange={handleChange} style={{marginRight: 8}}>
            <option value="tomato">الطماطم 🍅</option>
            <option value="cucumber">الخيار 🥒</option>
            <option value="pepper">الفلفل 🌶️</option>
          </select>
        </label>
        <label>الفترة (ثانية):
          <input type="number" name="interval" min={5} max={600} value={simSettings.interval} onChange={handleChange} style={{width: 60, marginRight: 8}} />
        </label>
      </div>
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(170px, 1fr))",
        gap: 12,
        width: "100%",
        marginBottom: 14
      }}>
        <RangeInput label="درجة الحرارة (°C)" minName="temperature_min" maxName="temperature_max" settings={simSettings} onChange={handleChange} />
        <RangeInput label="الرطوبة (%)" minName="humidity_min" maxName="humidity_max" settings={simSettings} onChange={handleChange} />
        <RangeInput label="PH" minName="ph_min" maxName="ph_max" settings={simSettings} onChange={handleChange} step={0.1} />
        <RangeInput label="شدة الإضاءة" minName="light_min" maxName="light_max" settings={simSettings} onChange={handleChange} />
      </div>
      <div style={{
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        gap: 12,
        width: "100%",
        margin: "18px 0 8px 0"
      }}>
        <button onClick={handleToggleSim}
          disabled={loading}
          style={{
            background: simActive ? "#d32f2f" : "#388e3c",
            color: "#fff",
            border: "none",
            borderRadius: 8,
            padding: "10px 38px",
            fontWeight: "bold",
            fontSize: "1.08rem",
            boxShadow: "0 1px 6px #0002",
            transition: "background 0.2s"
          }}>
          {simActive ? "⏹️ إيقاف المحاكاة" : "▶️ بدء المحاكاة"}
        </button>
        <span style={{
          color: simStatus.includes("نجاح") || simStatus.includes("تم") ? "#388e3c" : "#1976d2",
          fontWeight: "bold"
        }}>
          {simStatus}
        </span>
      </div>

      {/* جدول عرض كل القيم المولدة مع شريط تمرير */}
      <div style={{
        marginTop: 18,
        width: "100%",
        background: "#f6f8fa",
        borderRadius: 10,
        boxShadow: "0 1px 6px #0001",
        padding: "12px 8px"
      }}>
        <b style={{fontSize: "1.05rem", color: "#1976d2"}}>🛰️ جميع القيم المولدة من المحاكاة</b>
        <div style={{
          marginTop: 8,
          maxHeight: 220,
          overflowY: "auto",
          borderRadius: 8,
          background: "#fff",
          border: "1px solid #e3e3e3"
        }}>
          <table style={{fontSize: "0.98rem", width: "100%", borderCollapse: "collapse"}}>
            <thead style={{background: "#e3f2fd"}}>
              <tr>
                <th style={{padding: "6px 8px"}}>الوقت</th>
                <th style={{padding: "6px 8px"}}>درجة الحرارة</th>
                <th style={{padding: "6px 8px"}}>الرطوبة</th>
                <th style={{padding: "6px 8px"}}>PH</th>
                <th style={{padding: "6px 8px"}}>شدة الإضاءة</th>
              </tr>
            </thead>
            <tbody>
              {(sensorRows.length === 0) ? (
                <tr><td colSpan={5} style={{textAlign: "center", color: "#999"}}>لا توجد بيانات بعد</td></tr>
              ) : (
                [...sensorRows].reverse().map((row, i) => (
                  <tr key={i}>
                    <td style={{padding: "5px 8px"}}>{row.timestamp ? new Date(row.timestamp).toLocaleString() : "-"}</td>
                    <td style={{padding: "5px 8px"}}>{row.temperature}</td>
                    <td style={{padding: "5px 8px"}}>{row.humidity}</td>
                    <td style={{padding: "5px 8px"}}>{row.ph_level}</td>
                    <td style={{padding: "5px 8px"}}>{row.light_intensity}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
        <div style={{
          textAlign: "center",
          marginTop: 6,
          color: "#888",
          fontSize: "0.95rem"
        }}>
          يمكنك التمرير لرؤية جميع القيم المولدة القديمة
        </div>
      </div>
    </div>
  );
}

// مكون فرعي لحقول النطاق
function RangeInput({label, minName, maxName, settings, onChange, step=1}) {
  return (
    <div style={{display: "flex", flexDirection: "column", gap: 2}}>
      <span style={{fontWeight: "bold", fontSize: "0.98rem", marginBottom: 2}}>{label}</span>
      <div style={{display: "flex", gap: 6, alignItems: "center"}}>
        <input type="number" name={minName} value={settings[minName]} onChange={onChange} step={step} style={{width: 50}} />
        <span>إلى</span>
        <input type="number" name={maxName} value={settings[maxName]} onChange={onChange} step={step} style={{width: 50}} />
      </div>
    </div>
  );
}

export default LiveDataSimulatorControl;
