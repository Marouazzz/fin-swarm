import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import AlertDetail from "./pages/AlertDetail";
import Alerts from "./pages/Alerts";
import History from "./pages/History";
import Home from "./pages/Home";
import InvestigationDetail from "./pages/InvestigationDetail";
import Simulator from "./pages/Simulator";
import Transactions from "./pages/Transactions";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/alerts/:id" element={<AlertDetail />} />
        <Route path="/investigations/:id" element={<InvestigationDetail />} />
        <Route path="/transactions" element={<Transactions />} />
        <Route path="/history" element={<History />} />
        <Route path="/simulator" element={<Simulator />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
