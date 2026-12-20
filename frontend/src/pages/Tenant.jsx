import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, UnauthorizedError } from "../api";
import StatusChip from "../components/StatusChip";
import Confirm from "../components/Confirm";

const SECRET_FIELDS = [
  ["api_key", "API key"],
  ["client_id", "Client ID"],
  ["username", "Username"],
  ["password", "Password"],
];

function isoDay(offsetDays = 0) {
  const d = new Date();
  d.setUTCDate(d.getUTCDate() + offsetDays);
  return d.toISOString().slice(0, 10);
}

export default function Tenant() {
  const { slug } = useParams();
  const [tenant, setTenant] = useState(null);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);
  const [runOpen, setRunOpen] = useState(false);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [runDates, setRunDates] = useState({ start: isoDay(-30), end: isoDay(0) });
  const dialogOpen = runOpen || cancelOpen;
  const pollRef = useRef(null);

  const load = useCallback(async () => {
    try {
      setTenant(await apiFetch(`/api/tenants/${slug}`));
      setError("");
    } catch (e) {
      if (!(e instanceof UnauthorizedError)) setError(e.message);
    }
  }, [slug]);

  useEffect(() => { load(); }, [load]);

  // keep the status card fresh while a run is active (paused for dialogs)
  useEffect(() => {
    if (tenant?.status.state !== "running" || dialogOpen) return;
    pollRef.current = setInterval(load, 5000);
    return () => clearInterval(pollRef.current);
  }, [tenant?.status.state, dialogOpen, load]);

  // prefill the dates with the last run's range once known
  useEffect(() => {
    if (tenant?.status?.start_date && !runDates.touched) {
      setRunDates({
        start: tenant.status.start_date,
        end: tenant.status.end_date || isoDay(0),
      });
    }
  }, [tenant, runDates.touched]);

  function setDates(next) {
    setRunDates({ ...next, touched: true });
  }

  async function startRun() {
    setBusy(true);
    try {
      await apiFetch(`/api/tenants/${slug}/run`, {
        method: "POST",
        body: { start_date: runDates.start, end_date: runDates.end },
      });
      setRunOpen(false);
      await load();
    } catch (e) {
      setError(e.message);
      setRunOpen(false);
    } finally {
      setBusy(false);
    }
  }

  async function cancelRun() {
    setBusy(true);
    try {
      await apiFetch(`/api/tenants/${slug}/cancel`, { method: "POST", body: {} });
      setCancelOpen(false);
      await load();
    } catch (e) {
      setError(e.message);
      setCancelOpen(false);
    } finally {
      setBusy(false);
    }
  }

  async function saveSettings(event) {
    event.preventDefault();
    setBusy(true);
    setSaved(false);
    setError("");
    const body = Object.fromEntries(new FormData(event.target).entries());
    try {
      await apiFetch(`/api/tenants/${slug}/settings`, { method: "POST", body });
      setSaved(true);
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (error && !tenant) {
    return <><p className="error">{error}</p><Link to="/">Back to tenants</Link></>;
  }
  if (!tenant) return <p>Loading…</p>;

  const status = tenant.status;
  const running = status.state === "running";

  return (
    <>
      <h1>
        {tenant.display_name} <small>({tenant.slug})</small>{" "}
        <StatusChip state={status.state} />
      </h1>
      {error && <p className="error">{error}</p>}

      <div className="card">
        <p>
          {status.started && <small>started {status.started} </small>}
          {status.ended && <small>· ended {status.ended} </small>}
          {status.exit_code !== null && <small>· exit {status.exit_code} </small>}
          {status.reason && <span className="error">({status.reason})</span>}
        </p>
        {status.start_date && (
          <p><small>last range: {status.start_date} → {status.end_date}</small></p>
        )}
        {tenant.milestones && (
          <p>
            {tenant.milestones.count} stages done
            {tenant.milestones.failed_stage && <> · <span className="error">failed at: {tenant.milestones.failed_stage}</span></>}
            {tenant.milestones.last_stage && <> · last: {tenant.milestones.last_stage} at {tenant.milestones.last_at}</>}
          </p>
        )}
        <p>
          <Link to={`/tenants/${slug}/files`}>Extract files</Link> ·{" "}
          <Link to={`/metrics?tenant=${encodeURIComponent(slug)}`}>Metrics</Link> ·{" "}
          <small>contact: {tenant.contact_email || "—"}</small>
        </p>
      </div>

      <h2>Run</h2>
      <form className="row" onSubmit={(e) => { e.preventDefault(); if (!running) setRunOpen(true); }}>
        <label>
          Start date{" "}
          <input type="date" value={runDates.start}
            onChange={(e) => setDates({ ...runDates, start: e.target.value })} />
        </label>
        <label>
          End date{" "}
          <input type="date" value={runDates.end}
            onChange={(e) => setDates({ ...runDates, end: e.target.value })} />
        </label>
        <button type="submit" disabled={running}>Run</button>
        {running && (
          <button type="button" className="secondary"
            onClick={() => setCancelOpen(true)}>Cancel run</button>
        )}
        {running && <small>running since {status.started}</small>}
      </form>

      <h2>Settings</h2>
      <details>
        <summary>Display name, UKG credentials and contact email</summary>
        <form onSubmit={saveSettings}>
          <label>Display name <input name="display_name" defaultValue={tenant.display_name} /></label>
          <label>Base URL <input name="base_url" defaultValue={tenant.base_url} /></label>
          {SECRET_FIELDS.map(([name, label]) => (
            <label key={name}>
              {label}{" "}
              <input name={name} type="password" autoComplete="off"
                placeholder={tenant.secrets_set[name] ? "saved · leave blank to keep" : ""} />
            </label>
          ))}
          <label>Contact email <input name="contact_email" type="email" defaultValue={tenant.contact_email} /></label>
          <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
            <button type="submit" disabled={busy}>Save settings</button>
            {saved && <span className="saved">Settings saved.</span>}
          </div>
        </form>
      </details>

      <Confirm open={runOpen} onClose={() => setRunOpen(false)} busy={busy}
        onConfirm={startRun} confirmLabel="Start run">
        <p>Pull data from <strong>{runDates.start}</strong> to <strong>{runDates.end}</strong>?</p>
        {status.state !== "idle" && (
          <p className="error">Running again replaces all extracted tables with only this
            date range — data outside it is lost.</p>
        )}
      </Confirm>

      <Confirm open={cancelOpen} onClose={() => setCancelOpen(false)} busy={busy}
        onConfirm={cancelRun} confirmLabel="Cancel run">
        <p>Cancel the running extract for {tenant.display_name}? This run's progress is
          discarded.</p>
      </Confirm>
    </>
  );
}
