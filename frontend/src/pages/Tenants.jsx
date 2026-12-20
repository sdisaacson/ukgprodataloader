import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../api";
import StatusChip from "../components/StatusChip";

export default function Tenants() {
  const [tenants, setTenants] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch("/api/tenants")
      .then(setTenants)
      .catch((e) => setError(e.message));
  }, []);

  return (
    <>
      <h1>UKG Extracts Console</h1>
      {error && <p className="error">{error}</p>}
      {tenants?.map((t) => (
        <div className="card" key={t.slug} style={{ marginBottom: "0.75rem" }}>
          <p>
            <Link to={`/tenants/${t.slug}`}>
              <strong>{t.display_name}</strong>
            </Link>{" "}
            <small>({t.slug})</small> <StatusChip state={t.status.state} />
          </p>
          {t.contact_email && (
            <p>
              <small>contact: {t.contact_email}</small>
            </p>
          )}
        </div>
      ))}
      <p style={{ marginTop: "1rem" }}>
        <Link to="/tenants/new">+ New tenant</Link>
      </p>
    </>
  );
}
