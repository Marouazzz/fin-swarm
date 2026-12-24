import { Navigate, Route, Routes } from "react-router-dom";
import Layout from "./components/Layout";
import AlertDetail from "./pages/AlertDetail";
import Alerts from "./pages/Alerts";
import Analytics from "./pages/Analytics";
import Dashboard from "./pages/Dashboard";
import Guide from "./pages/Guide";
import History from "./pages/History";
import InvestigationDetail from "./pages/InvestigationDetail";
import Simulator from "./pages/Simulator";
import TransactionDetail from "./pages/TransactionDetail";
import Transactions from "./pages/Transactions";

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="/alerts" element={<Alerts />} />
        <Route path="/alerts/:id" element={<AlertDetail />} />
        <Route path="/transactions" element={<Transactions />} />
        <Route path="/transactions/:id" element={<TransactionDetail />} />
        <Route path="/investigations/:id" element={<InvestigationDetail />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/history" element={<History />} />
        <Route path="/simulator" element={<Simulator />} />
        <Route path="/guide" element={<Guide />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
