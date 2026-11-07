import { useState, type FormEvent } from "react";
import { Navigate } from "react-router-dom";
import { useAuth } from "../auth";
import { errorText } from "../hooks";
import { ErrorBox, Field } from "../components/ui";

const DEMO = [
  ["ayse.demir", "Departman başkanı"],
  ["kerem.aydin", "Proje lideri"],
  ["mert.kaya", "Çalışan"],
  ["selin.ozturk", "Finans"],
  ["can.ozkan", "Sistem yöneticisi"],
  ["zeynep.koc", "İK"],
  ["hakan.polat", "Yemekhane"],
];

export default function Login() {
  const { me, login } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  if (me) return <Navigate to="/" replace />;

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(username.trim(), password);
    } catch (err) {
      setError(errorText(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="login">
      <form className="card" onSubmit={submit}>
        <h1>WorkDesk</h1>
        <p className="muted">Şirket içi talep ve onay platformu</p>
        <Field label="Kullanıcı adı">
          <input value={username} onChange={(e) => setUsername(e.target.value)} autoFocus autoComplete="username" required />
        </Field>
        <Field label="Parola">
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} autoComplete="current-password" required />
        </Field>
        {error && <ErrorBox message={error} />}
        <button className="primary" disabled={busy}>
          {busy ? "Giriş yapılıyor…" : "Giriş yap"}
        </button>
        <details>
          <summary>Demo hesapları</summary>
          <p className="muted">Parola hepsinde <code>workdesk-demo-2026</code> (yalnızca yerel geliştirme).</p>
          <ul className="demo">
            {DEMO.map(([u, r]) => (
              <li key={u}>
                <button type="button" className="link" onClick={() => (setUsername(u), setPassword("workdesk-demo-2026"))}>
                  {u}
                </button>
                <small className="muted"> {r}</small>
              </li>
            ))}
          </ul>
        </details>
      </form>
    </div>
  );
}
