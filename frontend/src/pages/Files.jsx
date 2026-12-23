import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, apiFetchRaw, UnauthorizedError } from "../api";
import { formatBytes } from "../format";
import Confirm from "../components/Confirm";

export default function Files() {
  const { slug } = useParams();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(new Set());
  const [compressOpen, setCompressOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  // Per-table roll-up (the Company Pay Statements group is the long one):
  // true = file rows hidden. Groups start unrolled.
  const [rolled, setRolled] = useState({});
  const pollRef = useRef(null);
  const dialogOpen = compressOpen || deleteOpen;

  const collapsed = (table) => rolled[table] === true;

  const load = useCallback(async () => {
    try {
      setData(await apiFetch(`/api/tenants/${slug}/files`));
      setError("");
    } catch (e) {
      if (!(e instanceof UnauthorizedError)) setError(e.message);
    }
  }, [slug]);

  useEffect(() => { load(); }, [load]);

  const running = data?.compress?.state === "running";
  useEffect(() => {
    if (!running || dialogOpen) return;
    pollRef.current = setInterval(load, 5000);
    return () => clearInterval(pollRef.current);
  }, [running, dialogOpen, load]);

  const tables = [...new Set((data?.files || []).map((f) => f.table))];
  const allSelected = tables.length > 0 && tables.every((t) => selected.has(t));

  function toggleAll() {
    setSelected(allSelected ? new Set() : new Set(tables));
  }
  function toggleTable(table) {
    setSelected((prev) => {
      const next = new Set(prev);
      next.has(table) ? next.delete(table) : next.add(table);
      return next;
    });
  }

  async function compress() {
    setBusy(true);
    try {
      await apiFetch(`/api/tenants/${slug}/compress`, { method: "POST", body: { tables: [...selected] } });
      setCompressOpen(false);
      setSelected(new Set());
      await load();
    } catch (e) {
      setError(e.message);
      setCompressOpen(false);
    } finally {
      setBusy(false);
    }
  }

  async function deleteBatches() {
    setBusy(true);
    try {
      await apiFetch(`/api/tenants/${slug}/compressed/delete`, { method: "POST", body: {} });
      setDeleteOpen(false);
      await load();
    } catch (e) {
      setError(e.message);
      setDeleteOpen(false);
    } finally {
      setBusy(false);
    }
  }

  async function download(batchId, name) {
    const response = await apiFetchRaw(
      `/api/tenants/${slug}/files/download?batch=${encodeURIComponent(batchId)}&name=${encodeURIComponent(name)}`);
    if (!response.ok) { setError("download failed"); return; }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = name;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function copyPassphrase() {
    await navigator.clipboard.writeText(data.passphrase);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  if (error && !data) {
    return <><p className="error">{error}</p><Link to={`/tenants/${slug}`}>Back to tenant</Link></>;
  }
  if (!data) return <p>Loading…</p>;

  return (
    <>
      <h1>
        Extract files <small>· {slug}</small>
      </h1>
      <p><Link to={`/tenants/${slug}`}>← back to tenant</Link> · <Link to={`/metrics?tenant=${encodeURIComponent(slug)}`}>Metrics</Link></p>
      {error && <p className="error">{error}</p>}

      {data.passphrase && (
        <div className="card">
          <p><strong>Passphrase for batch {data.compress.batch_id}:</strong>{" "}
            <code>{data.passphrase}</code>{" "}
            <button type="button" className="secondary" style={{ padding: "0.1rem 0.5rem", fontSize: "0.8rem" }}
              onClick={copyPassphrase}>{copied ? "Copied!" : "Copy"}</button></p>
          <p><small>Hand this to the archive recipient over a different channel than the files
            themselves. It is not stored on the server — this panel disappears when the next batch
            starts or the server restarts, so copy it now.</small></p>
          {data.compress.emailed && <p><small>Emailed to {data.contact_email}.</small></p>}
          {data.compress.email_error &&
            <p className="error"><small>Email failed: {data.compress.email_error} — the passphrase above is still valid.</small></p>}
          {!data.compress.emailed && !data.compress.email_error && !data.smtp_ready &&
            <p className="error"><small>SMTP is not configured — the passphrase was not emailed. Set SMTP on the Settings page before sharing batches by email.</small></p>}
          {!data.compress.emailed && !data.compress.email_error && data.smtp_ready && !data.contact_email &&
            <p className="error"><small>No contact email on this tenant — the passphrase was not emailed. Set one in the tenant settings.</small></p>}
        </div>
      )}

      {running && (
        <div className="card">
          <p><span className="chip running">compressing</span> <small>batch {data.compress.batch_id} · {(data.compress.tables || []).join(", ")}</small></p>
        </div>
      )}
      {data.compress.state === "failed" && (
        <p className="error">Last compress batch failed{data.compress.reason ? ` (${data.compress.reason})` : ""}.</p>
      )}

      <h2>Compress and encrypt</h2>
      <div className="card">
        <div style={{ display: "flex", gap: "0.75rem", alignItems: "center", flexWrap: "wrap" }}>
          <label style={{ display: "flex", flexDirection: "row", alignItems: "center",
            gap: "0.4rem", cursor: "pointer", color: "var(--ink)" }}>
            <input type="checkbox" checked={allSelected} onChange={toggleAll}
              disabled={!tables.length || running} />
            <strong>Compress All</strong>
          </label>
          <button type="button" onClick={() => setCompressOpen(true)}
            disabled={!tables.length || running}>Compress and Encrypt</button>
          <button type="button" className="secondary" onClick={() => setDeleteOpen(true)}
            disabled={running}>Delete compressed files</button>
        </div>
        <p style={{ marginBottom: 0 }}>
          <small>Encryption replaces the originals: each selected table becomes one AES-256
            encrypted .zip, and the plaintext extract files are deleted after verification.</small>
        </p>
      </div>

      {!data.files.length && !data.batches.length && (
        <p>No completed extracts yet. Run the pipeline first.</p>
      )}
      {!data.files.length && data.batches.length > 0 && (
        <p><small>Raw extract files are hidden — this tenant's exports have been
          delivered as encrypted archives (below).</small></p>
      )}

      {data.files.length > 0 && (
        <table className="files" style={{ tableLayout: "fixed", width: "auto", minWidth: "min(40rem, 100%)" }}>
          <thead>
            <tr>
              <th style={{ width: "45%" }}>file</th>
              <th style={{ width: "8rem", textAlign: "right" }}>size</th>
              <th style={{ width: "6rem" }}></th>
            </tr>
          </thead>
          {tables.map((table) => {
            const entries = data.files.filter((f) => f.table === table);
            return (
              <tbody key={table}>
                <tr>
                  <td colSpan={2} style={{ paddingTop: "1.25rem", border: "none" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: "0.5rem" }}>
                      <label style={{ display: "flex", flexDirection: "row", alignItems: "center",
                        gap: "0.5rem", cursor: "pointer", color: "var(--ink)" }}>
                        <input type="checkbox" checked={selected.has(table)}
                          onChange={() => toggleTable(table)} />
                        <strong>{table}</strong>
                        <small>· {entries.length} file{entries.length !== 1 ? "s" : ""}</small>
                      </label>
                      <button type="button" className="secondary"
                        style={{ padding: "0 0.45rem", fontSize: "0.85rem", lineHeight: 1.4 }}
                        title={collapsed(table) ? "Unroll to show the files" : "Roll up to save space"}
                        onClick={() => setRolled((r) => ({ ...r, [table]: !collapsed(table) }))}
                      >{collapsed(table) ? "▸" : "▾"}</button>
                    </div>
                  </td>
                  <td style={{ border: "none" }}></td>
                </tr>
                {!collapsed(table) && entries.map((f) => (
                  <tr key={f.rel}>
                    <td style={{ paddingLeft: "2.5rem" }}>{f.name}</td>
                    <td style={{ textAlign: "right" }} title={`${f.size} bytes`}>{formatBytes(f.size)}</td>
                    <td><Link to={`/tenants/${slug}/files/view?file=${encodeURIComponent(f.rel)}`}>view</Link></td>
                  </tr>
                ))}
              </tbody>
            );
          })}
        </table>
      )}

      {data.batches.length > 0 && (
        <>
          <h2>Encrypted archives</h2>
          {data.batches.map((b) => (
            <div className="card" key={b.batch_id} style={{ marginBottom: "0.75rem" }}>
              <p><strong>Batch {b.batch_id}</strong> {b.created_at && <small>· {b.created_at}</small>}</p>
              <table className="files">
                <thead>
                  <tr><th>archive</th><th style={{ textAlign: "right" }}>size</th><th></th></tr>
                </thead>
                <tbody>
                  {b.archives.map((a) => (
                    <tr key={a.name}>
                      <td>{a.name}</td>
                      <td style={{ textAlign: "right" }} title={`${a.bytes} bytes`}>{formatBytes(a.bytes)}</td>
                      <td><a href="#" onClick={(e) => { e.preventDefault(); download(b.batch_id, a.name); }}>download</a></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ))}
        </>
      )}

      <Confirm open={compressOpen} onClose={() => setCompressOpen(false)} busy={busy}
        onConfirm={compress} confirmLabel="Compress and Encrypt">
        <p>Create encrypted archives for {selected.size} table{selected.size !== 1 ? "s" : ""}?
          The original extract files are <strong>deleted</strong> after encryption.</p>
        <p>One passphrase will be generated and shown once
          {data.contact_email ? ` (and emailed to ${data.contact_email})` : ""}.</p>
      </Confirm>

      <Confirm open={deleteOpen} onClose={() => setDeleteOpen(false)} busy={busy}
        onConfirm={deleteBatches} confirmLabel="Delete them">
        <p>Delete every encrypted archive for this tenant? This cannot be undone.</p>
      </Confirm>
    </>
  );
}
