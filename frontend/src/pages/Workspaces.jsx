import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, apiFetchRaw } from "../api";
import { loadClient } from "../perspective";

// Workspaces: named panel layouts over the tenant's joined tables (built by
// console/joindata.py) and every raw extract CSV. Panels are perspective
// viewers sharing one worker + one named table per dataset. Layouts persist
// in localStorage under workspaces:<slug> — private to this browser, never
// sent to the server.

function loadSaved(slug) {
  try {
    return sanitizeSaved(JSON.parse(window.localStorage.getItem(`workspaces:${slug}`)));
  } catch {
    // unparsable or inaccessible storage: an empty list, never a whitescreen
  }
  return {};
}

// Only workspaces whose every panel carries a real table descriptor come
// back: wrong-shaped entries ({"x":null}, panels: "bad", table: null) are
// dropped, not rendered and never crash the page.
function sanitizeSaved(parsed) {
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
  const clean = {};
  for (const [name, ws] of Object.entries(parsed)) {
    if (!ws || typeof ws !== "object" || Array.isArray(ws)) continue;
    const panels = Array.isArray(ws.panels)
      ? ws.panels.filter((p) => p && typeof p === "object"
        && p.table && typeof p.table === "object"
        && typeof p.table.name === "string"
        && (p.table.kind === "joined"
          || (p.table.kind === "raw" && typeof p.table.rel === "string")))
      : [];
    clean[name] = {
      panels: panels.map((p) => ({
        table: p.table,
        wide: !!p.wide,
        config: p.config ?? null,
      })),
    };
    // the UI cannot create an empty workspace; zero valid panels means the
    // entry was corrupt ({"panels":"nope"}, [null]) — drop it entirely
    if (!clean[name].panels.length) delete clean[name];
  }
  return clean;
}

function persistSaved(slug, next) {
  try {
    window.localStorage.setItem(`workspaces:${slug}`, JSON.stringify(next));
  } catch {
    // storage full or blocked: keep working, saving just does not stick
  }
}

function tableKey(table) {
  return table.kind === "joined" ? table.name : `raw:${table.rel}`;
}

function Panel({ slug, panel, ensureTable, registerViewer, onRemove, onToggle }) {
  const ref = useRef(null);
  const [error, setError] = useState("");
  const label = panel.table.kind === "joined" ? panel.table.name : panel.table.rel;

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const table = await ensureTable(panel.table);
        if (cancelled || !ref.current) return;
        await ref.current.load(table);
        if (panel.config) {
          try {
            await ref.current.restore(panel.config);
          } catch {
            // a config from an older layout may not restore cleanly; the
            // default view is still usable
          }
        }
      } catch (e) {
        if (!cancelled) setError(String(e).slice(0, 140));
      }
    })();
    return () => { cancelled = true; };
  }, [panel.table, panel.config, ensureTable]);

  return (
    <div className="card" style={{ gridColumn: panel.wide ? "span 2" : "auto", padding: "0.5rem" }}>
      <div style={{ display: "flex", gap: "0.75rem", alignItems: "baseline", padding: "0 0.25rem" }}>
        <strong>{label}</strong>
        <small>{panel.table.kind === "joined" ? "joined table" : "raw extract"}</small>
        <span style={{ marginLeft: "auto", display: "flex", gap: "0.5rem" }}>
          <button type="button" onClick={onToggle} title={panel.wide ? "narrow" : "wide"}>
            {panel.wide ? "⤡ narrow" : "⤢ wide"}
          </button>
          <button type="button" onClick={onRemove} title="remove panel">✕</button>
        </span>
      </div>
      {error && <p className="error">{error}</p>}
      <div style={{ position: "relative", height: 420 }}>
        <perspective-viewer
          ref={(el) => {
            ref.current = el;
            // the save flow reads viewer configs through this registry —
            // without it every saved workspace would carry null configs
            if (el) registerViewer(panel.id, el);
            else registerViewer(panel.id, null);
          }}
          style={{ position: "absolute", inset: 0 }} />
      </div>
    </div>
  );
}

export default function Workspaces() {
  const { slug } = useParams();
  const [tables, setTables] = useState(null);
  const [panels, setPanels] = useState([]);
  const [saved, setSaved] = useState({});
  const [active, setActive] = useState("");
  const [error, setError] = useState("");
  const [pick, setPick] = useState("");
  const workerRef = useRef(null);
  const dataRef = useRef(new Map()); // table key → worker table
  const viewerRefs = useRef(new Map()); // panel id → viewer element
  const nextId = useRef(1);

  useEffect(() => {
    setSaved(loadSaved(slug));
    let cancelled = false;
    (async () => {
      try {
        await loadClient();
        const perspective = await loadClient();
        workerRef.current = await perspective.worker();
        const payload = await apiFetch(`/api/tenants/${slug}/workspaces/tables`);
        if (!cancelled) setTables(payload?.tables ?? []);
      } catch (e) {
        if (!cancelled) setError(String(e).slice(0, 160));
      }
    })();
    return () => { cancelled = true; };
  }, [slug]);

  const ensureTable = useCallback(async (table) => {
    const key = tableKey(table);
    const existing = dataRef.current.get(key);
    if (existing) return existing; // resolved table or in-flight promise —
    // two panels on one table (a loaded workspace mounts both at once) must
    // share one worker.table() call, or Perspective rejects the duplicate
    const promise = (async () => {
      const url = table.kind === "joined"
        ? `/api/tenants/${slug}/workspaces/data?table=${encodeURIComponent(table.name)}`
        : `/api/tenants/${slug}/files/data?file=${encodeURIComponent(table.rel)}`;
      const response = await apiFetchRaw(url);
      if (!response.ok) throw new Error(`failed to load ${table.name} (${response.status})`);
      const buffer = await response.arrayBuffer();
      return workerRef.current.table(buffer, { name: key });
    })();
    dataRef.current.set(key, promise);
    try {
      const created = await promise;
      dataRef.current.set(key, created);
      return created;
    } catch (e) {
      dataRef.current.delete(key); // a failed load may be retried
      throw e;
    }
  }, [slug]);

  const addPanel = (event) => {
    const value = event.target.value;
    setPick("");
    if (!value) return;
    try {
      const table = JSON.parse(value);
      setPanels((current) => [...current, { id: nextId.current++, table, wide: false }]);
    } catch {
      // malformed option value: ignore
    }
  };

  const saveWorkspace = async () => {
    // always prompt, prefilled with the active name: saving under a new name
    // is also how a loaded workspace gets renamed
    const name = (window.prompt("Workspace name:", active) || "").trim();
    if (!name) return;
    const entries = [];
    for (const panel of panels) {
      const viewer = viewerRefs.current.get(panel.id);
      // a viewer still initializing throws on save() — treat it as not
      // ready so the save is refused, never half-written
      entries.push({
        table: panel.table,
        wide: panel.wide,
        config: viewer ? await viewer.save().catch(() => null) : null,
      });
    }
    if (entries.some((e) => !e.config)) {
      // a panel whose viewer never mounted would save a layout that loses
      // its view config — refuse rather than write a lossy workspace
      window.alert("A panel is still loading — try saving again in a moment.");
      return;
    }
    const next = { ...saved, [name]: { panels: entries } };
    setSaved(next);
    persistSaved(slug, next);
    setActive(name);
  };

  const loadWorkspace = (name) => {
    const ws = saved[name];
    if (!ws) return;
    viewerRefs.current.clear();
    setPanels((ws.panels || []).map((p, i) => ({
      id: nextId.current++, table: p.table, wide: !!p.wide, config: p.config,
    })));
    setActive(name);
  };

  const deleteWorkspace = (name) => {
    const next = { ...saved };
    delete next[name];
    setSaved(next);
    persistSaved(slug, next);
    if (active === name) setActive("");
  };

  const joined = (tables ?? []).filter((t) => t.kind === "joined");
  const raw = (tables ?? []).filter((t) => t.kind === "raw");

  return (
    <>
      <header style={{ display: "flex", gap: "1rem", alignItems: "baseline", flexWrap: "wrap", padding: "0.75rem 1.5rem" }}>
        <Link to={`/tenants/${slug}`}>← tenant</Link>
        <h1 style={{ margin: 0 }}>Workspaces</h1>
        {tables && (
          <select value={pick} onChange={addPanel}>
            <option value="">+ add panel…</option>
            {joined.length > 0 && (
              <optgroup label="Joined tables">
                {joined.map((t) => (
                  <option key={t.name}
                    value={JSON.stringify({ name: t.name, kind: "joined" })}>
                    {t.name} · {t.rows} rows
                  </option>
                ))}
              </optgroup>
            )}
            {raw.length > 0 && (
              <optgroup label="Raw extracts">
                {raw.map((t) => (
                  <option key={t.rel}
                    value={JSON.stringify({ name: t.name, kind: "raw", rel: t.rel })}>
                    {t.rel} · {t.rows ?? "?"} rows
                  </option>
                ))}
              </optgroup>
            )}
          </select>
        )}
        {panels.length > 0 && (
          <button type="button" onClick={saveWorkspace}>
            save workspace…
          </button>
        )}
        {Object.keys(saved).length > 0 && (
          <span style={{ display: "flex", gap: "0.5rem", alignItems: "baseline" }}>
            {Object.entries(saved).map(([name, ws]) => (
              <span key={name} style={{ display: "inline-flex", gap: "0.25rem", alignItems: "baseline" }}>
                <button type="button" onClick={() => loadWorkspace(name)}
                  style={name === active ? { fontWeight: 700 } : undefined}>
                  {name}
                </button>
                <button type="button" title="delete workspace"
                  onClick={() => deleteWorkspace(name)}>✕</button>
                <small>{(ws.panels || []).length}</small>
              </span>
            ))}
          </span>
        )}
        {error && <span className="error">{error}</span>}
      </header>
      <div style={{ padding: "0 1.5rem 1.5rem" }}>
        {tables === null && <p><small>loading…</small></p>}
        {tables !== null && tables.length === 0 && (
          <p>
            <small>No extracts yet — run an extract for this tenant first, then
            come back to build workspaces over the joined tables.</small>
          </p>
        )}
        {tables !== null && tables.length > 0 && panels.length === 0 && (
          <p>
            <small>Pick a table above to add a panel — each panel is a full
            perspective view (grid or chart). “pay_events” holds one row per
            employee/pay-date/deduction.</small>
          </p>
        )}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
          {panels.map((panel) => (
            <Panel key={panel.id} slug={slug} panel={panel} ensureTable={ensureTable}
              registerViewer={(id, el) => {
                if (el) viewerRefs.current.set(id, el);
                else viewerRefs.current.delete(id);
              }}
              onRemove={() => setPanels((current) => current.filter((p) => p.id !== panel.id))}
              onToggle={() => setPanels((current) => current.map((p) => (
                p.id === panel.id ? { ...p, wide: !p.wide } : p
              )))} />
          ))}
        </div>
      </div>
    </>
  );
}
