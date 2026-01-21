import React, { useState, useEffect } from "react";
export default function GreenhousesManager() {
  const [greenhouses, setGreenhouses] = useState([]);
  const [newGH, setNewGH] = useState({name: "", location: "", settings: ""});
  const [status, setStatus] = useState("");
  useEffect(() => {
    fetch("http://127.0.0.1:5000/list-greenhouses")
      .then(r=>r.json())
      .then(data=>setGreenhouses(data.greenhouses||[]));
  }, []);
  const handleAdd = () => {
    if (!newGH.name) return setStatus("ادخل اسم البيت");
    fetch("http://127.0.0.1:5000/add-greenhouse", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify(newGH)
    }).then(r=>r.json()).then(data=>{
      setStatus(data.status==="success"?"تم الإضافة":"خطأ");
      setNewGH({name:"",location:"",settings:""});
      setTimeout(()=>window.location.reload(), 700);
    });
  };
  // ... تعديل وحذف بنفس النمط
  return (
    <div>
      <h2>إدارة البيوت المحمية</h2>
      <input placeholder="اسم البيت" value={newGH.name} onChange={e=>setNewGH(g=>({...g,name:e.target.value}))}/>
      <input placeholder="الموقع" value={newGH.location} onChange={e=>setNewGH(g=>({...g,location:e.target.value}))}/>
      <input placeholder="إعدادات" value={newGH.settings} onChange={e=>setNewGH(g=>({...g,settings:e.target.value}))}/>
      <button onClick={handleAdd}>إضافة بيت جديد</button>
      <table>
        <thead><tr><th>الاسم</th><th>الموقع</th><th>الإعدادات</th></tr></thead>
        <tbody>
          {greenhouses.map(g => (
            <tr key={g.id}><td>{g.name}</td><td>{g.location}</td><td>{g.settings}</td></tr>
          ))}
        </tbody>
      </table>
      {status}
    </div>
  );
}
