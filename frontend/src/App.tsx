import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./auth";
import Layout from "./components/Layout";
import { Loading } from "./components/ui";
import Approvals from "./pages/Approvals";
import Assistant from "./pages/Assistant";
import Cafeteria from "./pages/Cafeteria";
import Dashboard from "./pages/Dashboard";
import Login from "./pages/Login";
import NewRequest from "./pages/NewRequest";
import RequestDetail from "./pages/RequestDetail";
import Requests from "./pages/Requests";

function Private() {
  const { me, ready } = useAuth();
  if (!ready) return <Loading />;
  return me ? <Layout /> : <Navigate to="/giris" replace />;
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
            <Route path="onaylar" element={<Approvals />} />
            <Route path="yemekhane" element={<Cafeteria />} />
            <Route path="asistan" element={<Assistant />} />
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  );
}
