import React, { useState, useEffect } from "react";

function SimSettingsManager({ open, onClose, onSelectSetting }) {
  const [settings, setSettings] = useState([]);
  const [form, setForm] = useState({
    plant: "",
    interval: 60,
    temperature_min: 22,
    temperature_max: 32,
    humidity_min: 40,
    humidity_max: 80,
    ph_min: 6.0,
    ph_max: 7.0,
    light_min: 300,
    light_max: 400
  });
  const [editing, setEditing] = useState(null);

  useEffect(() => {
    if (open) fetchSettings();
  }, [open]);

  function fetchSettings() {
    fetch("http://127.0.0.1:5000/sim-settings")
      .then(res => res.json())
      .then(setSettings);
  }

  function handleSave(e) {
    e.preventDefault();
    const method = editing ? "PUT" : "POST";
    const url = editing
      ? `http://127.0.0.1:5000/sim-settings/${editing.id}`
      : "http://127.0.0.1:5000/sim-settings";
    fetch(url, {
      method,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(form)
    }).then(() => {
      setForm({
        plant: "",
        interval: 60,
        temperature_min: 22,
        temperature_max: 32,
        humidity_min: 40,
        humidity_max: 80,
        ph_min: 6.0,
        ph_max: 7.0,
        light_min: 300,
        light_max: 400
      });
      setEditing(null);
      fetchSettings();
    });
  }

  function handleDelete(id) {
    if (!window.confirm("متأكد من الحذف؟")) return;
    fetch(`http://127.0.0.1:5000/sim-settings/${id}`, { method: "DELETE" }).then(fetchSettings);
  }

  return open && (
    <div className="modal">
      <h3>إدارة إعدادات المحاكاة</h3>
      <form onSubmit={handleSave}>
        <input value={form.plant} onChange={e => setForm(f => ({...f, plant: e.target.value}))} placeholder="النبتة" />
        <input type="number" value={form.interval} onChange={e => setForm(f => ({...f, interval: Number(e.target.value)}))} placeholder="الفاصل الزمني" />
        {/* باقي الحقول: temperature_min, temperature_max ... */}
        <button type="submit">{editing ? "تعديل" : "إضافة"}</button>
        {editing && <button type="button" onClick={() => setEditing(null)}>إلغاء</button>}
      </form>
      <hr />
      <h4>الإعدادات المحفوظة:</h4>
      {settings.map(s => (
        <div key={s.id}>
          <b>{s.plant}</b> | كل {s.interval} ثانية
          <button onClick={() => { setEditing(s); setForm(s); }}>تعديل</button>
          <button onClick={() => handleDelete(s.id)}>حذف</button>
          <button onClick={() => { onSelectSetting(s); onClose(); }}>تشغيل بهذا الإعداد</button>
        </div>
      ))}
      <button onClick={onClose}>إغلاق</button>
    </div>
  );
}

export default SimSettingsManager;
