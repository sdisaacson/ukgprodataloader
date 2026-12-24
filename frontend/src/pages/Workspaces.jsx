import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch, apiFetchRaw } from "../api";
import { loadClient } from "../perspective";

// Workspaces: named panel layouts over the tenant's joined tables (built by
// console/joindata.py) and every raw extract CSV. Panels are perspective
// viewers sharing one worker + one named table per dataset, tiled full-height
// with a per-panel maximize. Layouts persist in localStorage under
// workspaces:<slug> — private to this browser, never sent to the server.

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
        max: !!p.max,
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

function Panel({ panel, maximized, anyMax, ensureTable, registerViewer, onRemove, onMax }) {
  const ref = useRef(null);
  const [error, setError] = useState("");
  const key = tableKey(panel.table);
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
    <div className="card" data-panel={key} data-max={!!maximized}
      style={{
        gridColumn: panel.wide || maximized ? "span 2" : "auto",
        // a maximized panel is the only visible tile; the rest keep their
        // state (tables and configs) hidden underneath
        display: anyMax && !maximized ? "none" : "flex",
        flexDirection: "column",
        padding: "0.5rem",
        minHeight: 0,
      }}>
      <div style={{ display: "flex", gap: "0.75rem", alignItems: "baseline", padding: "0 0.25rem" }}>
        <strong>{label}</strong>
        <small>{panel.table.kind === "joined" ? "joined table" : "raw extract"}</small>
        <span style={{ marginLeft: "auto", display: "flex", gap: "0.5rem" }}>
          <button type="button" onClick={onMax}
            title={maximized ? "restore" : "maximize"}>
            {maximized ? "⤡ restore" : "⛶ maximize"}
          </button>
          <button type="button" onClick={onRemove} title="remove panel">✕</button>
        </span>
      </div>
      {error && <p className="error">{error}</p>}
      <div style={{ position: "relative", flex: 1, minHeight: 420 }}>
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

function Drawer({ open, onClose, joined, raw, onPick, onNewJoin }) {
  useEffect(() => {
    if (!open) return undefined;
    const onKey = (e) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <aside data-drawer={open ? "open" : "closed"} style={{
      position: "fixed", top: 0, right: 0, height: "100vh", width: 340,
      background: "var(--paper, #fff)", color: "inherit",
      boxShadow: "-2px 0 12px rgba(0,0,0,0.18)",
      transform: open ? "translateX(0)" : "translateX(105%)",
      transition: "transform 0.2s ease", zIndex: 50,
      padding: "1rem", overflowY: "auto",
    }}>
      <div style={{ display: "flex", alignItems: "baseline" }}>
        <h2 style={{ margin: "0 0 0.5rem" }}>Tables</h2>
        <button type="button" onClick={onClose} title="close"
          style={{ marginLeft: "auto" }}>✕</button>
      </div>
      <button type="button" data-new-join onClick={onNewJoin}
        style={{ width: "100%", marginBottom: "0.75rem" }}>
        ＋ new join…
      </button>
      {joined.length > 0 && (
        <>
          <h3 style={{ margin: "0.25rem 0" }}>Joined tables</h3>
          {joined.map((t) => (
            <button type="button" key={t.name} data-table-key={t.name}
              onClick={() => onPick({ name: t.name, kind: "joined" })}
              style={{ display: "flex", gap: "0.5rem", width: "100%", alignItems: "baseline" }}>
              <span>{t.name}</span>
              <small style={{ marginLeft: "auto" }}>{t.rows ?? "?"} × {t.cols ?? "?"}</small>
            </button>
          ))}
        </>
      )}
      {raw.length > 0 && (
        <>
          <h3 style={{ margin: "0.5rem 0 0.25rem" }}>Raw extracts</h3>
          {raw.map((t) => (
            <button type="button" key={t.rel}
              data-table-key={`raw:${t.rel}`}
              onClick={() => onPick({ name: t.name, kind: "raw", rel: t.rel })}
              style={{ display: "flex", gap: "0.5rem", width: "100%", alignItems: "baseline" }}>
              <span>{t.rel}</span>
              <small style={{ marginLeft: "auto" }}>{t.rows ?? "?"} × {t.cols ?? "?"}</small>
            </button>
          ))}
        </>
      )}
      {joined.length === 0 && raw.length === 0 && (
        <p><small>No tables hosted yet.</small></p>
      )}
    </aside>
  );
}

export default function Workspaces() {
  const { slug } = useParams();
  const [tables, setTables] = useState(null);
  const [panels, setPanels] = useState([]);
  const [saved, setSaved] = useState({});
  const [active, setActive] = useState("");
  const [error, setError] = useState("");
  const [drawerOpen, setDrawerOpen] = useState(false);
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

  const addPanel = (table) => {
    setPanels((current) => [...current, { id: nextId.current++, table, wide: false, max: false }]);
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
        max: panel.max,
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
      id: nextId.current++, table: p.table, wide: !!p.wide, max: !!p.max,
      config: p.config,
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
  const anyMax = panels.some((p) => p.max);

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh" }}>
      <header style={{ display: "flex", gap: "1rem", alignItems: "baseline", flexWrap: "wrap", padding: "0.6rem 1.5rem" }}>
        <Link to={`/tenants/${slug}`}>← tenant</Link>
        <h1 style={{ margin: 0 }}>Workspaces</h1>
        {tables && (
          <button type="button" title="tables" onClick={() => setDrawerOpen(true)}>
            ☰ tables
          </button>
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
      <div style={{ flex: 1, minHeight: 0, overflowY: "auto", padding: "0 1.5rem 1.5rem" }}>
        {tables === null && <p><small>loading…</small></p>}
        {tables !== null && tables.length === 0 && (
          <p>
            <small>No extracts yet — run an extract for this tenant first, then
            come back to build workspaces over the joined tables.</small>
          </p>
        )}
        {tables !== null && tables.length > 0 && panels.length === 0 && (
          <p>
            <small>Open ☰ tables to add a panel — each panel is a full
            perspective view (grid or chart). “pay_events” holds one row per
            employee/pay-date/deduction.</small>
          </p>
        )}
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr",
          gridAutoRows: "minmax(420px, 1fr)", gap: "0.75rem" }}>
          {panels.map((panel) => (
            <Panel key={panel.id} panel={panel} maximized={panel.max} anyMax={anyMax}
              ensureTable={ensureTable}
              registerViewer={(id, el) => {
                if (el) viewerRefs.current.set(id, el);
                else viewerRefs.current.delete(id);
              }}
              onRemove={() => setPanels((current) => current.filter((p) => p.id !== panel.id))}
              onMax={() => setPanels((current) => current.map((p) => (
                p.id === panel.id ? { ...p, max: !p.max } : p
              )))} />
          ))}
        </div>
      </div>
      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)}
        joined={joined} raw={raw} onPick={addPanel}
        onNewJoin={() => { /* join builder lands with Task 3 */ }} />
    </div>
  );
}
