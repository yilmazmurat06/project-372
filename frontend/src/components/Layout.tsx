import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { ROLE_LABEL } from "../format";
import { useFetch } from "../hooks";
import { ThemeToggle } from "../theme";
import type { RequestRow } from "../types";

export default function Layout() {
  const { me, logout, canApprove, has, can, displayName } = useAuth();
  // Dar ekranda menü kapalı başlar; sayfa değişince kapanır.
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  useEffect(() => setOpen(false), [pathname]);
  const pending = useFetch(() => api.get<{ items: RequestRow[] }>("/approvals", { limit: 1 }));
  const links: [string, string][] = [
    ["/", "Ana sayfa"],
    ["/talepler", "Taleplerim"],
    ["/talepler/yeni", "Yeni talep"],
    ["/izinler", "İzinlerim"],
    ["/lisanslar", "Lisanslarım"],
    ["/araclar", "Araç takvimi"],
    ["/yemekhane", "Yemek takvimi"],
    ["/asistan", "BEM Asistan"],
    ["/bildirimler", "Bildirimler"],
  ];
  if (canApprove || pending.data?.items.length) links.splice(3, 0, ["/onaylar", "Onay kutusu"]);
  if (can("delegation.manage")) links.splice(links.findIndex(([to]) => to === "/izinler"), 0, ["/vekalet", "Vekâlet"]);
  const manage: [string, string][] = [];
  if (has("FINANCE")) manage.push(["/odemeler", "Ödemeler"]);
  if (has("ADMIN", "FINANCE", "DEPT_HEAD")) manage.push(["/raporlar", "Raporlar"]);
  if (["employee.manage", "leave.manage", "role.assign", "organization.manage", "asset.manage", "config.manage", "cafeteria.manage", "policy.upload"].some(can))
    manage.push(["/yonetim", "Yönetim paneli"]);
  return (
    <div className="shell">
      <aside className={open ? "side open" : "side"}>
        <Link to="/" className="brand" aria-label="WorkDesk ana sayfa">WorkDesk</Link>
        <button type="button" className="nav-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Kapat" : "Menü"}</button>
        <nav>
          {links.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/" || to === "/talepler"}>
              {label}
            </NavLink>
          ))}
          {manage.length > 0 && <span className="nav-group">Yönetim</span>}
          {manage.map(([to, label]) => <NavLink key={to} to={to}>{label}</NavLink>)}
        </nav>
        <div className="who">
          <div className="who-name">{displayName}</div>
          {me?.department_name && <small className="muted">{me.department_name}</small>}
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
