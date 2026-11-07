import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../auth";
import { ROLE_LABEL } from "../format";

export default function Layout() {
  const { me, logout } = useAuth();
  const links: [string, string][] = [
    ["/", "Ana sayfa"],
    ["/talepler", "Taleplerim"],
    ["/talepler/yeni", "Yeni talep"],
    ["/onaylar", "Onay kutusu"],
  ];
  return (
    <div className="shell">
      <aside className="side">
        <div className="brand">WorkDesk</div>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/" || to === "/talepler"}>
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="who">
          <div>Çalışan #{me?.employee_id}</div>
          <small className="muted">{me?.roles.map((r) => ROLE_LABEL[r] ?? r).join(" · ")}</small>
          <button className="link" onClick={logout}>
            Çıkış yap
          </button>
        </div>
      </aside>
      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}
