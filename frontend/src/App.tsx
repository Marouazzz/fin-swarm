import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import Alerts from "./pages/Alerts";
import AlertDetail from "./pages/AlertDetail";
import History from "./pages/History";
import InvestigationDetail from "./pages/InvestigationDetail";
import Investigations from "./pages/Investigations";
import Simulator from "./pages/Simulator";
import Transactions from "./pages/Transactions";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Navigate to="/alerts" replace />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/alerts/:id" element={<AlertDetail />} />
        <Route path="/investigations" element={<Investigations />} />
        <Route path="/investigations/:id" element={<InvestigationDetail />} />
        <Route path="/transactions" element={<Transactions />} />
        <Route path="/simulator" element={<Simulator />} />
        <Route path="/history" element={<History />} />
        <Route path="*" element={<Navigate to="/alerts" replace />} />
      </Route>
    </Routes>
  );
}
