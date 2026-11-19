import { useState } from "react";
import EmployeePicker from "../../components/EmployeePicker";
import type { EmployeeSummary } from "../../types";

// Kayıtta yalnızca numarası bulunan çalışan alanı (yönetici, proje lideri, departman başkanı).
// Mevcut değer numarayla gösterilir; "Değiştir" ile isimle aranarak yenisi seçilir.
export default function EmployeeIdField({ value, onChange, label }: { value: number | null; onChange: (id: number | null) => void; label?: string }) {
  const [picked, setPicked] = useState<EmployeeSummary | null>(null);
  const [editing, setEditing] = useState(value == null);
  if (!editing && value != null)
    return (
      <div className="file-chip">
        <span className="grow">{picked && picked.employee_id === value ? <b>{picked.first_name} {picked.last_name}</b> : <>Çalışan <b>#{value}</b></>}</span>
        <button type="button" className="link" onClick={() => setEditing(true)}>Değiştir</button>
        <button type="button" className="icon-btn" aria-label={`${label ?? "Çalışan"} alanını temizle`} onClick={() => { onChange(null); setPicked(null); setEditing(true); }}>×</button>
      </div>
    );
  return (
    <EmployeePicker
      value={null}
      includeInactive
      onChange={(e) => {
        if (!e) return;
        setPicked(e);
        onChange(e.employee_id);
        setEditing(false);
      }}
    />
  );
}
