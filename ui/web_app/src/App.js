// src/App.js
import React, { useState } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import NavigationBar from "./components/NavigationBar";
import HomePage from "./pages/HomePage";
import ControlDashboard from "./pages/ControlDashboard";
import PredictDashboard from "./pages/PredictDashboard";
import CleanDataForm from "./pages/CleanDataForm";
import TrainModelForm from "./pages/TrainModelForm";
import CommunityPage from "./pages/Community";
import LiveDataCollection from "./pages/LiveDataCollection";
import ExperimentsManager from "./pages/ExperimentsManager";

function App() {
  const [updatesEnabled, setUpdatesEnabled] = useState(true);
  const [sensorSource, setSensorSource] = useState("real");
  const [experimentId, setExperimentId] = useState(null);

  return (
    <BrowserRouter>
      <NavigationBar />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/control" element={
          <ControlDashboard
            updatesEnabled={updatesEnabled}
            setUpdatesEnabled={setUpdatesEnabled}
            sensorSource={sensorSource}
            setSensorSource={setSensorSource}
            experimentId={experimentId}
            setExperimentId={setExperimentId}
          />
        } />
        <Route path="/predict" element={
          <PredictDashboard
            updatesEnabled={updatesEnabled}
            sensorSource={sensorSource}
            setSensorSource={setSensorSource}
            experimentId={experimentId}
            setExperimentId={setExperimentId}
          />
        } />
        <Route path="/clean-data" element={<CleanDataForm />} />
        <Route path="/train-model" element={<TrainModelForm />} />
        <Route path="/community" element={<CommunityPage />} />
        <Route path="/collect-live-data" element={<LiveDataCollection />} />
        <Route path="/experiments" element={
          <ExperimentsManager
            experimentId={experimentId}
            setExperimentId={setExperimentId}
          />
        } />
      </Routes>
    </BrowserRouter>
  );
}

export default App;
