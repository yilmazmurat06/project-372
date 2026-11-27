import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Layout from "./components/Layout";
import { Loading } from "./components/ui";
import Approvals from "./pages/Approvals";
import Assistant from "./pages/Assistant";
import Cafeteria from "./pages/Cafeteria";
import Dashboard from "./pages/Dashboard";
import Delegations from "./pages/Delegations";
import Manage from "./pages/manage/Manage";
import Leaves from "./pages/Leaves";
import Licenses from "./pages/Licenses";
import Login from "./pages/Login";
import NewRequest from "./pages/NewRequest";
import Notifications from "./pages/Notifications";
import Payments from "./pages/Payments";
import Reports from "./pages/Reports";
import RequestDetail from "./pages/RequestDetail";
import Requests from "./pages/Requests";
import Vehicles from "./pages/Vehicles";

function Private() {
  const { me, ready } = useAuth();
  if (!ready) return <Loading />;
  return me ? <Layout /> : <Navigate to="/giris" replace />;
}

// Menüde görünmeyen bir sayfaya adresle gelinirse ana sayfaya döner; asıl yetki kontrolü backend'dedir.
function Guard({ roles, children }: { roles: string[]; children: React.ReactNode }) {
  const { has } = useAuth();
  return has(...roles) ? <>{children}</> : <Navigate to="/" replace />;
}

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/giris" element={<Login />} />
          <Route element={<Private />}>
            <Route index element={<Dashboard />} />
            <Route path="talepler" element={<Requests />} />
            <Route path="talepler/yeni" element={<NewRequest />} />
            <Route path="talepler/:id" element={<RequestDetail />} />
            <Route path="talepler/:id/duzenle" element={<NewRequest key="duzenle" />} />
            <Route path="onaylar" element={<Approvals />} />
            <Route path="yemekhane" element={<Cafeteria />} />
            <Route path="asistan" element={<Assistant />} />
            <Route path="izinler" element={<Leaves />} />
            <Route path="lisanslar" element={<Licenses />} />
            <Route path="araclar" element={<Vehicles />} />
            <Route path="bildirimler" element={<Notifications />} />
            <Route path="vekalet" element={<Delegations />} />
            <Route path="yonetim/*" element={<Manage />} />
            <Route path="odemeler" element={<Guard roles={["FINANCE"]}><Payments /></Guard>} />
            <Route path="raporlar" element={<Guard roles={["ADMIN", "FINANCE", "DEPT_HEAD"]}><Reports /></Guard>} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
