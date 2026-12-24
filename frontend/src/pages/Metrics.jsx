import { useCallback, useEffect, useState } from "react";
import { apiFetch } from "../api";

// Runs — what users actually care about: which Start/Stop window a run
// covered, when it started and completed, and what each stage is doing
// right now. No dlt terminology; percents appear only when a total is
// known (the API omits them otherwise).

const STAGES = [
  ["paygroup_payperiods", "Pay calendar"],
  ["company_pay_statements", "Pay statements"],
  ["pay_register", "Pay register"],
  ["payroll_deductions_history", "Deductions history"],
  ["employee_employment_details", "Employment details"],
  ["employee_job_history_details", "Job history"],
  ["employee_compensation_details", "Compensation"],
  ["person_details", "Person details"],
  ["employee_demographic_details", "Demographics"],
  ["employee_education", "Education"],
];

const OUTCOME = {
  running: ["running", "Running"],
  done: ["done", "Completed"],
  failed: ["failed", "Failed"],
  cancelled: ["idle", "Cancelled"],
  idle: ["idle", "—"],
};

function when(iso) {
  return iso ? iso.slice(0, 19).replace("T", " ") : "—";
}

function duration(started, ended) {
  if (!started) return "—";
  const from = new Date(started);
  const to = ended ? new Date(ended) : Date.now();
  let s = Math.max(0, Math.round((to - from) / 1000));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  s %= 60;
  return h ? `${h}h ${m}m` : m ? `${m}m ${s}s` : `${s}s`;
}

function day(iso) {
  return iso ? iso.slice(0, 10) : "—";
}

function fmt_secs(secs) {
  if (secs == null) return "";
  if (secs < 60) return `${Math.round(secs)}s`;
  const m = Math.floor(secs / 60);
  const s = Math.round(secs % 60);
  if (m < 60) return `${m}m ${s}s`;
  return `${Math.floor(m / 60)}h ${m % 60}m`;
}

function StageRow({ label, stage }) {
  const chipClass = stage.state === "done" ? "done"
    : stage.state === "failed" ? "failed"
      : stage.state === "running" ? "running" : "idle";
  const chipLabel = stage.phase || (stage.state === "pending" ? "pending" : stage.state);
  const detail = [
    stage.done != null
      ? (stage.total != null && stage.state !== "done"
        ? `${stage.done} / ${stage.total} requests` : `${stage.done ?? 0} requests`)
      : "",
    stage.rows != null ? `${stage.rows.toLocaleString()} rows` : "",
    fmt_secs(stage.duration_sec),
    stage.exception || "",
  ].filter(Boolean).join(" · ");
  return (
    <tr>
      <td>{label}</td>
      <td><span className={`chip ${chipClass}`}>{chipLabel}</span></td>
      <td style={{ minWidth: "10rem" }}>
        {stage.state === "running" && (
          <div className="bar">
            <span style={stage.percent != null ? { width: `${stage.percent}%` } : undefined} />
          </div>
        )}
      </td>
      <td><small>{detail}</small></td>
    </tr>
  );
}

function RunCard({ run, progress }) {
  const [chip, label] = OUTCOME[run.state] || OUTCOME.idle;
  return (
    <fieldset className="card">
      <legend>
        {day(run.start_date)} → {day(run.end_date)}
        {" "}<span className={`chip ${chip}`}>{label}</span>
      </legend>
      <table>
        <tbody>
          <tr>
            <td>Started</td>
            <td>{when(run.started)}</td>
            <td>Completed</td>
            <td>{when(run.ended)}</td>
            <td>Duration</td>
            <td>{duration(run.started, run.ended)}</td>
            {run.exit_code != null && run.exit_code !== 0 && (
              <td><small className="error">exit {run.exit_code}{run.reason ? ` · ${run.reason}` : ""}</small></td>
            )}
          </tr>
        </tbody>
      </table>
      {progress && (
        <table>
          <thead>
            <tr><th>Stage</th><th>State</th><th>Progress</th><th>Detail</th></tr>
          </thead>
          <tbody>
            {STAGES.map(([name, label]) => (
              <StageRow key={name} name={name} label={label}
                        stage={(progress.per_stage || {})[name] || { state: "pending" }} />
            ))}
          </tbody>
        </table>
      )}
    </fieldset>
  );
}

export default function Metrics() {
  const [tenants, setTenants] = useState(null);
  const [slug, setSlug] = useState("");
  const [data, setData] = useState(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    apiFetch("/api/tenants").then((list) => {
      setTenants(list);
      if (list.length && !slug) setSlug(list[0].slug);
    }).catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const load = useCallback(() => {
    if (!slug) return;
    apiFetch(`/api/tenants/${slug}/runs`).then(setData).catch(() => {});
  }, [slug]);

  useEffect(() => { load(); }, [load, tick]);

  const running = data?.current?.state === "running";
  useEffect(() => {
    if (!running) return;
    const id = setInterval(() => setTick((t) => t + 1), 2000);
    return () => clearInterval(id);
  }, [running]);

  return (
    <div className="runs">
      <h1>Runs</h1>
      {tenants && tenants.length > 1 && (
        <label style={{ maxWidth: "22rem", marginBottom: "1rem" }}>
          Tenant
          <select value={slug} onChange={(e) => setSlug(e.target.value)}>
            {tenants.map((t) => (
              <option key={t.slug} value={t.slug}>{t.display_name}</option>
            ))}
          </select>
        </label>
      )}
      {tenants && !tenants.length && (
        <p><small>No tenants are shared with you yet — ask an administrator to
          grant you access from Settings → Access.</small></p>
      )}
      {data && (
        <>
          <h2 style={{ marginTop: "1.25rem" }}>Current</h2>
          <RunCard run={data.current} progress={data.current?.progress} />
          <h2 style={{ marginTop: "1.5rem" }}>History</h2>
          {data.history?.length ? data.history.map((run, i) => (
            <RunCard key={i} run={run} />
          )) : <p><small>No finished runs recorded yet.</small></p>}
        </>
      )}
    </div>
  );
}
