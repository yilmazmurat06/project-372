import { NavLink, Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "../../auth";
import { Page } from "../../components/ui";
import Catalogs from "./Catalogs";
import Currencies from "./Currencies";
import Employees from "./Employees";
import LeaveCorrection from "./LeaveCorrection";
import Policies from "./Policies";
import Projects from "./Projects";
import Reassign from "./Reassign";

// Yönetim paneli: sekmeler kullanıcının izinlerine göre görünür; her işlem backend'de ayrıca yetki denetiminden geçer.
// Bağlantılar mutlak yol: React Router 7'de "yonetim/*" içindeki göreli yol, bulunulan sekmenin altına eklenir
// (/yonetim/calisanlar/projeler) ve "*" yönlendirmesiyle sonsuz döngüye girer.
export default function Manage() {
  const { can } = useAuth();
  const tabs: [string, string, boolean, JSX.Element][] = [
    ["calisanlar", "Çalışanlar", can("employee.manage") || can("role.assign"), <Employees />],
    ["izin-duzeltme", "İzin düzeltmesi", can("leave.manage"), <LeaveCorrection />],
    ["projeler", "Projeler", can("organization.manage"), <Projects />],
    ["yeniden-atama", "Onay yeniden atama", can("organization.manage"), <Reassign />],
    ["kataloglar", "Kataloglar", ["organization.manage", "leave.manage", "asset.manage", "config.manage", "cafeteria.manage"].some(can), <Catalogs />],
    ["doviz", "Döviz kurları", can("config.manage"), <Currencies />],
    ["mevzuat", "Mevzuat", can("policy.upload"), <Policies />],
  ];
  const visible = tabs.filter((t) => t[2]);
  if (!visible.length) return <Navigate to="/" replace />;
  return (
    <Page title="Yönetim paneli">
      <nav className="tabs" aria-label="Yönetim bölümleri">
        {visible.map(([path, label]) => <NavLink key={path} to={`/yonetim/${path}`}>{label}</NavLink>)}
      </nav>
      <Routes>
        <Route index element={<Navigate to={`/yonetim/${visible[0][0]}`} replace />} />
        {visible.map(([path, , , el]) => <Route key={path} path={path} element={el} />)}
        <Route path="*" element={<Navigate to={`/yonetim/${visible[0][0]}`} replace />} />
      </Routes>
    </Page>
  );
}
