import { Link, NavLink, Outlet } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { ROLE_LABEL } from "../format";
import { useFetch } from "../hooks";
import { ThemeToggle } from "../theme";
import type { RequestRow } from "../types";

export default function Layout() {
  const { me, logout, canApprove } = useAuth();
  const pending = useFetch(() => api.get<{ items: RequestRow[] }>("/approvals", { limit: 1 }));
  const links: [string, string][] = [
    ["/", "Ana sayfa"],
    ["/talepler", "Taleplerim"],
    ["/talepler/yeni", "Yeni talep"],
    ["/yemekhane", "Yemek takvimi"],
    ["/asistan", "BEM Asistan"],
  ];
  if (canApprove || pending.data?.items.length) links.splice(3, 0, ["/onaylar", "Onay kutusu"]);
  return (
    <div className="shell">
      <aside className="side">
        <Link to="/" className="brand" aria-label="WorkDesk ana sayfa">WorkDesk</Link>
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
          <ThemeToggle />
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
