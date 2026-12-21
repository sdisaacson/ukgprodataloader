import { Fragment, useCallback, useEffect, useRef, useState } from "react";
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

// Per-file data rows (CSV without header; the Company Pay Statements .jsonl
// pages counted individually), grouped under per-table subtotals with the
// grand total last. Produced after each successful run or on demand via the
// background trigger button; with no manifest yet the card offers one.
function RowCountsCard({ slug, counts, load }) {
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState("");
  const baselineRef = useRef(null);

  // counting runs server-side in the background; poll until the manifest's
  // generated_at moves past the one we started from (bounded stop after 60s)
  useEffect(() => {
    if (!waiting) return;
    const fresh = counts && counts.generated_at !== baselineRef.current;
    if (fresh) { setWaiting(false); return; }
    const id = setInterval(() => load().catch(() => {}), 1500);
    const stop = setTimeout(() => setWaiting(false), 60000);
    return () => { clearInterval(id); clearTimeout(stop); };
  }, [waiting, counts, load]);

  async function run() {
    setError("");
    try {
      baselineRef.current = counts?.generated_at ?? null;
      await apiFetch(`/api/tenants/${slug}/rowcounts`, { method: "POST" });
      setWaiting(true);
    } catch (e) {
      if (!(e instanceof UnauthorizedError)) setError(e.message);
    }
  }

  if (!counts) {
    return (
      <>
        <h2>Extract row counts</h2>
        <div className="card">
          <p>
            Not counted yet. Counts are written automatically after each
            successful export — or count the already-exported files now.
          </p>
          <button type="button" onClick={run} disabled={waiting}>
            {waiting ? "Counting…" : "Count rows"}
          </button>
          {error && <p><small>{error}</small></p>}
        </div>
      </>
    );
  }

  const byTable = {};
  for (const [rel, rows] of Object.entries(counts.files)) {
    const [table, name] = rel.split("/");
    (byTable[table] ||= []).push([name, rows]);
  }
  return (
    <>
      <h2>Extract row counts</h2>
      <div className="card">
        <table>
          <tbody>
            {Object.entries(byTable).map(([table, files]) => (
              <Fragment key={table}>
                <tr>
                  <td><strong>{table}</strong></td>
                  <td><strong>{(counts.tables[table] ?? 0).toLocaleString()}</strong></td>
                </tr>
                {files.map(([name, rows]) => (
                  <tr key={name}>
                    <td style={{ paddingLeft: "1.25rem" }}><small>{name}</small></td>
                    <td><small>{rows.toLocaleString()}</small></td>
                  </tr>
                ))}
              </Fragment>
            ))}
            <tr>
              <td><strong>Total</strong></td>
              <td><strong>{counts.total_rows.toLocaleString()}</strong></td>
            </tr>
          </tbody>
        </table>
        <small>
          counted {counts.generated_at}
          {" · "}
          <button type="button" onClick={run} disabled={waiting}>
            {waiting ? "Counting…" : "Re-count rows"}
          </button>
        </small>
        {error && <p><small>{error}</small></p>}
      </div>
    </>
  );
}

const CHECK_LABELS = {
  pay_statements_vs_employment_details: "Pay Statements ↔ Employment Details",
  employment_details_vs_pay_register: "Employment Details ↔ Pay Register",
  employment_details_vs_payroll_deductions_history: "Employment Details ↔ Payroll Deductions History",
  employment_details_vs_person_details: "Employment Details ↔ Person Details (employee_id)",
  employment_details_vs_job_history_details: "Employment Details ↔ Job History (employee_id)",
};

function ReconciliationCard({ slug, report, load }) {
  const [waiting, setWaiting] = useState(false);
  const [error, setError] = useState("");
  const baselineRef = useRef(null);

  // computing parses every pay-statement page (minutes on large tenants):
  // it runs server-side in the background; poll until the report's
  // generated_at moves past the one we started from (bounded stop)
  useEffect(() => {
    if (!waiting) return;
    const fresh = report && report.generated_at !== baselineRef.current;
    if (fresh) { setWaiting(false); return; }
    const id = setInterval(() => load().catch(() => {}), 3000);
    const stop = setTimeout(() => setWaiting(false), 10 * 60 * 1000);
    return () => { clearInterval(id); clearTimeout(stop); };
  }, [waiting, report, load]);

  async function run() {
    setError("");
    try {
      baselineRef.current = report?.generated_at ?? null;
      await apiFetch(`/api/tenants/${slug}/reconciliation`, { method: "POST" });
      setWaiting(true);
    } catch (e) {
      if (!(e instanceof UnauthorizedError)) setError(e.message);
    }
  }

  return (
    <>
      <h2>Data completeness</h2>
      <div className="card">
        {report ? (
          <>
            <p>
              {report.ok
                ? "✅ Every employee number and employee_id reconciles across the exported files."
                : "❌ Gaps found between the exported files — see the checks below."}
            </p>
            <table>
              <thead>
                <tr>
                  <th>Check</th><th>Matched</th><th>Only in left</th><th>Only in right</th><th></th>
                </tr>
              </thead>
              <tbody>
                {report.checks.map((c) => (
                  <tr key={c.check}>
                    <td>
                      {CHECK_LABELS[c.check] || c.check}
                      <br /><small>{c.a_label} ↔ {c.b_label}</small>
                      {c.missing.length > 0 && (
                        <><br /><small>missing files: {c.missing.join(", ")}</small></>
                      )}
                    </td>
                    <td>{c.matched.toLocaleString()}</td>
                    <td>
                      {c.only_in_a.toLocaleString()}
                      {(c.only_in_a_values || c.only_in_a_sample || []).length > 0 && (
                        <> <small style={{ wordBreak: "break-all" }}>
                          {(c.only_in_a_values || c.only_in_a_sample).join(", ")}</small></>
                      )}
                    </td>
                    <td>
                      {c.only_in_b.toLocaleString()}
                      {(c.only_in_b_values || c.only_in_b_sample || []).length > 0 && (
                        <> <small style={{ wordBreak: "break-all" }}>
                          {(c.only_in_b_values || c.only_in_b_sample).join(", ")}</small></>
                      )}
                    </td>
                    <td>{c.ok ? "✅" : "❌"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {report.errors.length > 0 && (
              <p><small>⚠️ {report.errors.length} file(s) could not be read fully.</small></p>
            )}
            <small>
              checked {report.generated_at}
              {" · "}
              <button type="button" onClick={run} disabled={waiting}>
                {waiting ? "Reconciling…" : "Re-run reconciliation"}
              </button>
            </small>
            {error && <p><small>{error}</small></p>}
          </>
        ) : (
          <>
            <p>
              Not computed yet — it runs automatically after each successful
              export, or you can start it now. Large exports take a while
              (every pay-statement page is parsed); the page updates when done.
            </p>
            <button type="button" onClick={run} disabled={waiting}>
              {waiting ? "Reconciling…" : "Reconcile now"}
            </button>
            {error && <p><small>{error}</small></p>}
          </>
        )}
      </div>
    </>
  );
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
  const [sftpKey, setSftpKey] = useState("");
  const [sftpKeyName, setSftpKeyName] = useState("");
  const [sftpSaved, setSftpSaved] = useState(false);
  const [sftpBusy, setSftpBusy] = useState(false);
  const [uploadOpen, setUploadOpen] = useState(false);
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

  // follow a background SFTP upload until it finishes
  useEffect(() => {
    if (tenant?.sftp_upload?.state !== "running") return;
    const id = setInterval(load, 3000);
    return () => clearInterval(id);
  }, [tenant?.sftp_upload?.state, load]);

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

  async function saveSftp(event) {
    event.preventDefault();
    setSftpBusy(true);
    setSftpSaved(false);
    setError("");
    const body = Object.fromEntries(new FormData(event.target).entries());
    body.key = sftpKey;
    body.key_name = sftpKeyName;
    try {
      await apiFetch(`/api/tenants/${slug}/sftp`, { method: "POST", body });
      setSftpSaved(true);
      setSftpKey("");
      setSftpKeyName("");
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setSftpBusy(false);
    }
  }

  async function uploadSftp() {
    setSftpBusy(true);
    try {
      await apiFetch(`/api/tenants/${slug}/sftp/upload`, { method: "POST", body: {} });
      setUploadOpen(false);
      await load();
    } catch (e) {
      setError(e.message);
      setUploadOpen(false);
    } finally {
      setSftpBusy(false);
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

      <RowCountsCard slug={slug} counts={tenant.row_counts} load={load} />
      <ReconciliationCard slug={slug} report={tenant.reconciliation} load={load} />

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

      <h2>SFTP</h2>
      <details>
        <summary>SFTP destination and upload{tenant.sftp?.url ? " — configured" : ""}</summary>
        <form onSubmit={saveSftp}>
          <label>SFTP URL <input name="url" defaultValue={tenant.sftp?.url || ""}
            placeholder="sftp://host:22/path" /></label>
          <label>Username <input name="username" defaultValue={tenant.sftp?.username || ""} /></label>
          <label>Password <input name="password" type="password" autoComplete="off"
            placeholder={tenant.sftp?.password_set ? "saved · leave blank to keep" : ""} /></label>
          <label>
            {tenant.sftp?.key_set
              ? `SSH key file — saved${tenant.sftp?.key_name ? `: ${tenant.sftp.key_name}` : ""}; choose a file only to replace it`
              : "SSH key file (optional)"}{" "}
            <input type="file" onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) { f.text().then(setSftpKey); setSftpKeyName(f.name); }
              else { setSftpKey(""); setSftpKeyName(""); }
            }} />
          </label>
          <div style={{ display: "flex", gap: "0.75rem", alignItems: "center" }}>
            <button type="submit" disabled={sftpBusy}>Save SFTP</button>
            {sftpSaved && <span className="saved">SFTP settings saved.</span>}
            <button type="button" className="secondary"
              disabled={sftpBusy || !tenant.sftp?.url || running
                || tenant.sftp_upload?.state === "running"}
              onClick={() => setUploadOpen(true)}>
              {tenant.sftp_upload?.state === "running" ? "Uploading…" : "Upload exports…"}
            </button>
          </div>
        </form>
        {tenant.sftp_upload && (
          <p><small>
            last upload: {tenant.sftp_upload.state}
            {tenant.sftp_upload.files?.length > 0 && <> · {tenant.sftp_upload.files.join(", ")}</>}
            {tenant.sftp_upload.error && <span className="error"> · {tenant.sftp_upload.error}</span>}
          </small></p>
        )}
      </details>

      <Confirm open={uploadOpen} onClose={() => setUploadOpen(false)} busy={sftpBusy}
        onConfirm={uploadSftp} confirmLabel="Upload">
        <p>Upload the exported files to <strong>{tenant.sftp?.url}</strong>?</p>
        <p>Each table is zipped with AES-256 encryption and the passphrase is
          emailed to the tenant contact — only the .zip archives are uploaded.
          Afterwards the Extract Files screen lists only the archives.</p>
      </Confirm>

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
