import { useEffect, useId, useRef, useState } from "react";
import { api } from "../api";
import type { EmployeeSummary } from "../types";

// Ad, soyad veya kullanıcı adıyla çalışan arama (GET /employees). Yazmayı 250 ms bekleyip arar;
// sonuçlar klavyeyle (↑ ↓ Enter Esc) seçilebilir.
export default function EmployeePicker({
  value,
  onChange,
  placeholder = "Ad, soyad veya kullanıcı adı",
  includeInactive = false,
  required,
}: {
  value: EmployeeSummary | null;
  onChange: (e: EmployeeSummary | null) => void;
  placeholder?: string;
  includeInactive?: boolean;
  required?: boolean;
}) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<EmployeeSummary[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const list = useId();
  const seq = useRef(0);

  useEffect(() => {
    if (!open) return;
    const n = ++seq.current;
    setLoading(true);
    const t = setTimeout(() => {
      api
        .get<EmployeeSummary[]>("/employees", { q: q.trim(), limit: 20, include_inactive: includeInactive || undefined })
        .then((r) => n === seq.current && (setItems(r), setActive(0), setError(null)))
        .catch((e) => n === seq.current && setError(e.message))
        .finally(() => n === seq.current && setLoading(false));
    }, 250);
    return () => clearTimeout(t);
  }, [q, open, includeInactive]);

  const pick = (e: EmployeeSummary) => {
    onChange(e);
    setOpen(false);
    setQ("");
  };

  if (value)
    return (
      <div className="file-chip">
        <span className="grow">
          <b>{value.first_name} {value.last_name}</b> <small className="muted">· {value.department_name} · {value.job_title}{!value.is_active && " · pasif"}</small>
        </span>
        <button type="button" className="icon-btn" aria-label="Seçimi kaldır" title="Seçimi kaldır" onClick={() => onChange(null)}>×</button>
      </div>
    );

  return (
    <div className="picker">
      <input
        role="combobox"
        aria-expanded={open}
        aria-controls={list}
        aria-autocomplete="list"
        placeholder={placeholder}
        value={q}
        required={required}
        onChange={(e) => { setQ(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)}
        onBlur={() => setTimeout(() => setOpen(false), 150)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, items.length - 1)); }
          else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
          else if (e.key === "Enter" && open && items[active]) { e.preventDefault(); pick(items[active]); }
          else if (e.key === "Escape") setOpen(false);
        }}
      />
      {open && (
        <ul className="picker-list" id={list} role="listbox">
          {error ? <li className="muted">{error}</li> : loading && !items.length ? <li className="muted">Aranıyor…</li> : items.length === 0 ? (
            <li className="muted">Sonuç yok.</li>
          ) : (
            items.map((e, i) => (
              <li
                key={e.employee_id}
                role="option"
                aria-selected={i === active}
                className={i === active ? "on" : ""}
                onMouseEnter={() => setActive(i)}
                onMouseDown={(ev) => { ev.preventDefault(); pick(e); }}
              >
                <b>{e.first_name} {e.last_name}</b>
                <small className="muted">{e.department_name} · {e.job_title}{!e.is_active && " · pasif"}</small>
              </li>
            ))
          )}
        </ul>
      )}
    </div>
  );
}
