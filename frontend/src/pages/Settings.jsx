import { useEffect, useState } from "react";
import { apiFetch } from "../api";

export default function Settings() {
  const [form, setForm] = useState(null);
  const [smtpPassword, setSmtpPassword] = useState("");
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    apiFetch("/api/settings")
      .then(setForm)
      .catch((e) => setError(e.message));
  }, []);

  function set(key, value) {
    setForm((f) => ({ ...f, [key]: value }));
    setSaved(false);
  }

  async function save(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await apiFetch("/api/settings", {
        method: "POST",
        body: {
          extracts_root: form.extracts_root,
          concurrency_cap: Number(form.concurrency_cap) || 0,
          smtp_host: form.smtp_host,
          smtp_port: Number(form.smtp_port) || 0,
          smtp_from: form.smtp_user, // the username doubles as the sender address
          smtp_user: form.smtp_user,
          smtp_tls: form.smtp_tls,
          smtp_password: smtpPassword, // blank = keep the saved value
        },
      });
      setSaved(true);
      setSmtpPassword("");
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (error && !form) return <p className="error">{error}</p>;
  if (!form) return <p>Loading…</p>;

  return (
    <>
      <h1>Settings</h1>
      {error && <p className="error">{error}</p>}
      <form onSubmit={save}>
        <fieldset>
          <legend>General</legend>
          <label>Extracts root <input name="extracts_root" value={form.extracts_root}
            onChange={(e) => set("extracts_root", e.target.value)} /></label>
          <p><small>Folder where pipeline extracts are written; encrypted archives are
            created beside them.</small></p>
          <label>Concurrency cap <input name="concurrency_cap" type="number" min="1"
            value={form.concurrency_cap}
            onChange={(e) => set("concurrency_cap", e.target.value)} /></label>
          <p><small>How many tenants may run pipelines at the same time.</small></p>
        </fieldset>
        <fieldset>
          <legend>SMTP Settings</legend>
          <label>SMTP host <input name="smtp_host" value={form.smtp_host}
            onChange={(e) => set("smtp_host", e.target.value)} /></label>
          <label>SMTP port <input name="smtp_port" type="number" value={form.smtp_port}
            onChange={(e) => set("smtp_port", e.target.value)} /></label>
          <label>Username <input name="smtp_user" value={form.smtp_user}
            onChange={(e) => set("smtp_user", e.target.value)} /></label>
          <label>Password <input name="smtp_password" type="password" autoComplete="new-password"
            value={smtpPassword}
            placeholder={form.smtp_password_set ? "saved · leave blank to keep" : ""}
            onChange={(e) => { setSmtpPassword(e.target.value); setSaved(false); }} /></label>
          <p><small>Also used as the sender address. Blank username = no authentication.
            The password is saved server-side (never shown again); an SMTP_PASSWORD
            environment variable overrides it at send time. SMTP delivers archive
            passphrases to each tenant's contact email.</small></p>
          <label>TLS mode
            <select name="smtp_tls" value={form.smtp_tls}
              onChange={(e) => set("smtp_tls", e.target.value)}>
              <option value="starttls">STARTTLS (port 587)</option>
              <option value="ssl">SSL (port 465)</option>
              <option value="none">None</option>
            </select>
          </label>
        </fieldset>
        <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
          <button type="submit" disabled={busy}>Save settings</button>
          {saved && <span className="saved">Settings saved.</span>}
        </div>
      </form>
    </>
  );
}
