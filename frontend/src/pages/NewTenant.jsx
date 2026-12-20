import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiFetch } from "../api";

const FIELDS = [
  ["display_name", "Display name", "text"],
  ["base_url", "Base URL", "text"],
  ["api_key", "API key", "password"],
  ["client_id", "Client ID", "password"],
  ["username", "Username", "password"],
  ["password", "Password", "password"],
];

export default function NewTenant() {
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const form = new FormData(event.target);
    const body = Object.fromEntries(form.entries());
    try {
      const { slug } = await apiFetch("/api/tenants", { method: "POST", body });
      navigate(`/tenants/${slug}`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>New tenant</h1>
      {error && <p className="error">{error}</p>}
      <form onSubmit={submit}>
        {FIELDS.map(([name, label, type]) => (
          <label key={name}>
            {label} <input name={name} type={type} required={name === "display_name" || name === "base_url"} />
          </label>
        ))}
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create tenant"}
        </button>
      </form>
    </>
  );
}
