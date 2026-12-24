import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { apiFetch } from "../api";

// Credential fields are plain text on purpose: hidden password-type inputs
// invite browser password managers to autofill a saved site login over them,
// which once stored "admin" as an API key. The password field keeps its type
// with new-password autocomplete so managers offer nothing pre-saved.
const FIELDS = [
  ["display_name", "Display name", "text", "off"],
  ["base_url", "Base URL", "text", "off"],
  ["api_key", "API key", "text", "off"],
  ["client_id", "Client ID", "text", "off"],
  ["username", "Username", "text", "off"],
  ["password", "Password", "password", "new-password"],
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
        {FIELDS.map(([name, label, type, autoComplete]) => (
          <label key={name}>
            {label}{" "}
            <input name={name} type={type} autoComplete={autoComplete}
              spellCheck={false}
              required={name === "display_name" || name === "base_url"
                || FIELDS.slice(2).some(([n]) => n === name)} />
          </label>
        ))}
        <button type="submit" disabled={busy}>
          {busy ? "Creating…" : "Create tenant"}
        </button>
      </form>
    </>
  );
}
