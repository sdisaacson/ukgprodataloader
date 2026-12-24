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
function validDescriptor(t) {
  if (!t || typeof t !== "object") return false;
  if (t.kind === "clientjoin") {
    // a hostile hand must never reach worker.join: key a string, type from
    // the verified enum, both sides valid, renames string→string if present
    if (typeof t.key !== "string" || !["inner", "left", "outer"].includes(t.join_type)) {
      return false;
    }
    if (t.keyRight !== undefined && typeof t.keyRight !== "string") return false;
    if (!validDescriptor(t.left) || !validDescriptor(t.right)) return false;
    if (t.renames !== undefined) {
      if (!t.renames || typeof t.renames !== "object") return false;
      for (const side of [t.renames.left, t.renames.right]) {
        if (side === undefined || side === null) continue;
        if (typeof side !== "object") return false;
        if (Object.entries(side).some(([k, v]) => typeof k !== "string" || typeof v !== "string")) {
          return false;
        }
      }
    }
    return true;
  }
  if (typeof t.name !== "string") return false;
  if (t.kind === "joined") return true;
  if (t.kind === "raw") return typeof t.rel === "string";
  if (t.kind === "rawtable") return true;
  return false;
}

function sanitizeSaved(parsed) {
  if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) return {};
  const clean = {};
  for (const [name, ws] of Object.entries(parsed)) {
    if (!ws || typeof ws !== "object" || Array.isArray(ws)) continue;
    const panels = Array.isArray(ws.panels)
      ? ws.panels.filter((p) => p && typeof p === "object"
        && validDescriptor(p.table))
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
  if (table.kind === "joined") return table.name;
  if (table.kind === "raw") return `raw:${table.rel}`;
  if (table.kind === "rawtable") return `table:${table.name}`;
  const key = table.keyRight && table.keyRight !== table.key
    ? `${table.key}>${table.keyRight}` : table.key;
  return `join:${table.join_type}:${tableKey(table.left)}:${tableKey(table.right)}:${key}`;
}

function panelLabel(table) {
  if (table.kind === "clientjoin") {
    return `${table.left.name} ⟕ ${table.right.name} · ${table.join_type}`;
  }
  if (table.kind === "raw") return table.rel;
  return table.name; // joined + rawtable
}

// The verified client join aborts on any same-named non-key column and on
// keys spelled differently — the builder computes server-side renames once,
// saves them in the descriptor, and every reload reuses them.
function joinRenames(leftCols, rightCols, leftLabel, rightLabel, key, keyRight) {
  const rSet = new Set(rightCols);
  const lSet = new Set(leftCols);
  const same = leftLabel === rightLabel;
  const pl = same ? "l" : leftLabel;
  const pr = same ? "r" : rightLabel;
  const rl = {};
  const rr = {};
  for (const c of leftCols) {
    if (c !== key && rSet.has(c)) rl[c] = `${pl}__${c}`;
  }
  for (const c of rightCols) {
    if (c !== keyRight && c !== key && lSet.has(c)) rr[c] = `${pr}__${c}`;
  }
  if (keyRight && keyRight !== key) rr[keyRight] = key;
  return [rl, rr];
}

const renamePairs = (renames) => Object.entries(renames)
  .map(([old, new_]) => `${old}:${new_}`).join(",");
const renameKey = (renames) => Object.entries(renames)
  .map(([old, new_]) => `${old}>${new_}`).join(",");

function Panel({ panel, maximized, anyMax, ensureTable, registerViewer, onRemove, onMax,
                 joined, raw, onPick }) {
  const ref = useRef(null);
  const [error, setError] = useState("");
  const blank = !panel.table;
  const key = blank ? null : tableKey(panel.table);
  const label = blank ? "empty viewer" : panelLabel(panel.table);
  const removable = blank && panel.id !== "blank";

  useEffect(() => {
    if (blank) return undefined;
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
    <div data-panel={blank ? "blank" : key} data-max={!!maximized}
      style={{
        gridColumn: panel.wide || maximized ? "span 2" : "auto",
        // a maximized panel is the only visible tile; the rest keep their
        // state (tables and configs) hidden underneath
        display: anyMax && !maximized ? "none" : "flex",
        flexDirection: "column",
        minWidth: 0,
        minHeight: 0,
        // bare tiles over the hairline grid — no card chrome, like the
        // files viewer
        background: "var(--paper, #fff)",
      }}>
      {!blank && (
        <div style={{ display: "flex", gap: "0.75rem", alignItems: "baseline", padding: "0.3rem 0.75rem", minWidth: 0 }}>
          <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
            fontSize: "12px", fontWeight: 600 }}>{label}</span>
          <span style={{ flexShrink: 0, fontSize: "12px", opacity: 0.7 }}>
            {panel.table.kind === "joined" ? "joined table"
              : panel.table.kind === "rawtable" ? "raw table" : "raw extract"}</span>
          <span style={{ marginLeft: "auto", display: "flex", gap: "0.5rem" }}>
            <button type="button" onClick={onMax}
              title={maximized ? "restore" : "maximize"}>
              {maximized ? "⤡ restore" : "⛶ maximize"}
            </button>
            <button type="button" onClick={onRemove} title="remove panel">✕</button>
          </span>
        </div>
      )}
      {blank && removable && (
        <div style={{ display: "flex", alignItems: "baseline", padding: "0.3rem 0.75rem" }}>
          <span style={{ fontSize: "12px", opacity: 0.7 }}>pick a table below</span>
          <button type="button" onClick={onRemove} title="remove panel"
            style={{ marginLeft: "auto" }}>✕</button>
        </div>
      )}
      {error && <p className="error">{error}</p>}
      <div style={{ position: "relative", flex: 1, minHeight: 0 }}>
        {blank
          ? <FileList joined={joined} raw={raw} onPick={onPick} />
          : <perspective-viewer
              ref={(el) => {
                ref.current = el;
                // the save flow reads viewer configs through this registry —
                // without it every saved workspace would carry null configs
                if (el) registerViewer(panel.id, el);
                else registerViewer(panel.id, null);
              }}
              style={{ position: "absolute", inset: 0 }} />}
      </div>
    </div>
  );
}

function JoinForm({ joined, raw, join, onJoinField, onJoinApply, onJoinClose }) {
  useEffect(() => {
    const onKey = (e) => { if (e.key === "Escape") onJoinClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onJoinClose]);

  const options = [
    ...joined.map((t) => [t.name, t.name]),
    ...raw.map((t) => [`table:${t.name}`, t.name]),
  ];
  const byKey = {};
  for (const t of joined) byKey[t.name] = t;
  for (const t of raw) byKey[`table:${t.name}`] = t;
  const leftEntry = join?.left ? byKey[join.left] : null;
  const rightEntry = join?.right ? byKey[join.right] : null;
  const common = leftEntry && rightEntry
    ? (leftEntry.columns ?? []).filter((c) => (rightEntry.columns ?? []).includes(c))
    : [];
  const cross = leftEntry && rightEntry && common.length === 0;

  // a popover under the header button — the page body stays pure viewers,
  // like the files viewer
  return (
    <div data-join-form style={{ position: "absolute", top: "100%", left: "8.5rem",
      zIndex: 20, border: "1px solid rgba(0,0,0,0.15)", borderRadius: 6,
      padding: "0.75rem", display: "grid", gap: "0.5rem", minWidth: "20rem",
      background: "var(--paper, #fff)", boxShadow: "0 4px 16px rgba(0,0,0,0.12)" }}>
      <strong>Join two tables</strong>
      <label style={{ display: "grid", gap: "0.15rem" }}>
        <small>left table</small>
        <select data-join-left value={join.left ?? ""} onChange={onJoinField("left")}>
          <option value="">— pick —</option>
          {options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
        </select>
      </label>
      <label style={{ display: "grid", gap: "0.15rem" }}>
        <small>right table</small>
        <select data-join-right value={join.right ?? ""} onChange={onJoinField("right")}>
          <option value="">— pick —</option>
          {options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}
        </select>
      </label>
      {leftEntry && rightEntry && !cross && (
        <label style={{ display: "grid", gap: "0.15rem" }}>
          <small>join key (in both tables)</small>
          <select data-join-key value={join.key ?? ""} onChange={onJoinField("key")}>
            <option value="">— pick —</option>
            {common.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
        </label>
      )}
      {cross && (
        <>
          <label style={{ display: "grid", gap: "0.15rem" }}>
            <small>left key</small>
            <select data-join-key value={join.key ?? ""} onChange={onJoinField("key")}>
              <option value="">— pick —</option>
              {(leftEntry.columns ?? []).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
          <label style={{ display: "grid", gap: "0.15rem" }}>
            <small>right key (renamed to match)</small>
            <select data-join-key-right value={join.keyRight ?? ""} onChange={onJoinField("keyRight")}>
              <option value="">— pick —</option>
              {(rightEntry.columns ?? []).map((c) => <option key={c} value={c}>{c}</option>)}
            </select>
          </label>
        </>
      )}
      <label style={{ display: "grid", gap: "0.15rem" }}>
        <small>join type</small>
        <select data-join-type value={join.type} onChange={onJoinField("type")}>
          <option value="inner">inner — rows matching on both sides</option>
          <option value="left">left — keep every left row</option>
          <option value="outer">outer — keep every row from both</option>
        </select>
      </label>
      <div style={{ display: "flex", gap: "0.5rem" }}>
        <button type="button" data-join-apply onClick={onJoinApply}
          disabled={!(join.left && join.right && join.key && (!cross || join.keyRight))}>
          join
        </button>
        <button type="button" onClick={onJoinClose}>cancel</button>
      </div>
      <small>Colliding columns are auto-prefixed with their table name.
      For a right join, swap the two sides.</small>
    </div>
  );
}

// the table list lives INSIDE an empty viewer tile: click a name and that
// tile loads it. Same viewer-sized text as the panels themselves.
function FileList({ joined, raw, onPick }) {
  const row = (key, label, descriptor) => (
    <button type="button" key={key} data-table-key={key}
      onClick={() => onPick(descriptor)}
      title={label}
      style={{ display: "flex", gap: "0.5rem", width: "100%", alignItems: "baseline",
        border: "none", background: "transparent", color: "inherit",
        padding: "0.3rem 0.5rem", cursor: "pointer", textAlign: "left" }}>
      <span style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap",
        fontSize: "12px" }}>
        {label}
      </span>
    </button>
  );
  return (
    <div data-file-list style={{ position: "absolute", inset: 0, overflowY: "auto",
      padding: "0.75rem 1rem" }}>
      {joined.length > 0 && (
        <>
          <h3 style={{ margin: "0.1rem 0.5rem 0.1rem", fontSize: "12px", opacity: 0.7 }}>Joined tables</h3>
          {joined.map((t) => row(t.name, t.name, { name: t.name, kind: "joined" }))}
        </>
      )}
      {raw.length > 0 && (
        <>
          <h3 style={{ margin: "0.5rem 0.5rem 0.1rem", fontSize: "12px", opacity: 0.7 }}>Raw extracts</h3>
          {raw.map((t) => row(`table:${t.name}`, t.name, { name: t.name, kind: "rawtable" }))}
        </>
      )}
      {joined.length + raw.length === 0 && (
        <p style={{ padding: "0 0.5rem", fontSize: "12px" }}>No tables hosted yet.</p>
      )}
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
  const [join, setJoin] = useState(null); // null | {left, right, type, key, keyRight}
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

  const ensureTableRef = useRef(null);
  const ensureTable = useCallback(async (table, renames) => {
    const base = tableKey(table);
    const key = renames && Object.keys(renames).length
      ? `${base}#r=${renameKey(renames)}` : base;
    const existing = dataRef.current.get(key);
    if (existing) return existing; // resolved table or in-flight promise —
    // two panels on one table (a loaded workspace mounts both at once) must
    // share one worker.table() call, or Perspective rejects the duplicate
    const promise = (async () => {
      if (table.kind === "clientjoin") {
        const left = await ensureTableRef.current(table.left, table.renames?.left);
        const right = await ensureTableRef.current(table.right, table.renames?.right);
        return await workerRef.current.join(left, right, table.key,
          { join_type: table.join_type });
      }
      let url = table.kind === "joined"
        ? `/api/tenants/${slug}/workspaces/data?table=${encodeURIComponent(table.name)}`
        : table.kind === "rawtable"
        ? `/api/tenants/${slug}/files/data?table=${encodeURIComponent(table.name)}`
        : `/api/tenants/${slug}/files/data?file=${encodeURIComponent(table.rel)}`;
      if (renames && Object.keys(renames).length) {
        url += `&rename=${encodeURIComponent(renamePairs(renames))}`;
      }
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
  ensureTableRef.current = ensureTable;

  const addPanel = (table) => {
    setPanels((current) => [...current, { id: nextId.current++, table, wide: false, max: false }]);
  };

  // "+ viewer": an empty tile whose in-viewer list loads whatever is picked
  const addBlank = () => {
    setPanels((current) => [...current, { id: nextId.current++, table: null, wide: false, max: false }]);
  };
  // picking inside a tile loads it THERE (the list is the tile's open menu)
  const pickInPanel = (panelId) => (descriptor) => {
    setPanels((current) => current.map((p) => (
      p.id === panelId ? { ...p, table: descriptor, config: undefined, wide: false, max: false } : p
    )));
  };
  const pickFirst = (descriptor) => {
    setPanels([{ id: nextId.current++, table: descriptor, wide: false, max: false }]);
  };

  const joined = (tables ?? []).filter((t) => t.kind === "joined");
  const raw = (tables ?? []).filter((t) => t.kind === "rawtable");
  const anyMax = panels.some((p) => p.max);

  const onJoinField = (field) => (event) => {
    const value = event.target.value || undefined;
    setJoin((j) => {
      const next = { ...j, [field]: value };
      // a key chosen before a table changed may not exist in the new pair —
      // but changing the join type must keep the chosen key
      if (field === "left" || field === "right") {
        next.key = undefined;
        next.keyRight = undefined;
      }
      return next;
    });
  };

  const onJoinApply = () => {
    if (!join?.left || !join?.right || !join?.key) return;
    const byKey = {};
    for (const t of joined) byKey[t.name] = t;
    for (const t of raw) byKey[`table:${t.name}`] = t;
    const leftEntry = byKey[join.left];
    const rightEntry = byKey[join.right];
    if (!leftEntry || !rightEntry) return;
    const keyRight = join.keyRight && join.keyRight !== join.key ? join.keyRight : undefined;
    const sideDescriptor = (entry) => entry.kind === "joined"
      ? { name: entry.name, kind: "joined" }
      : entry.kind === "rawtable"
      ? { name: entry.name, kind: "rawtable" }
      : { name: entry.name, kind: "raw", rel: entry.rel };
    const descriptor = {
      kind: "clientjoin",
      left: sideDescriptor(leftEntry),
      right: sideDescriptor(rightEntry),
      key: join.key,
      join_type: join.type,
    };
    if (keyRight) descriptor.keyRight = keyRight;
    const [rl, rr] = joinRenames(
      leftEntry.columns ?? [], rightEntry.columns ?? [],
      leftEntry.name, rightEntry.name, join.key, keyRight);
    if (Object.keys(rl).length || Object.keys(rr).length) {
      descriptor.renames = { left: rl, right: rr };
    }
    addPanel(descriptor);
    setJoin(null);
  };

  if (import.meta.env.DEV) {
    // harness seam: the join assertions read result tables through dataRef
    window.__workspaces = { dataRef, sanitizeSaved, tableKey };
  }

  const saveWorkspace = async () => {
    // always prompt, prefilled with the active name: saving under a new name
    // is also how a loaded workspace gets renamed
    const name = (window.prompt("Workspace name:", active) || "").trim();
    if (!name) return;
    const entries = [];
    for (const panel of panels) {
      if (!panel.table) continue; // empty tiles carry no state to save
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

  // the files-viewer frame: absolute below the nav, thin header, the rest is
  // pure viewer surface tiled edge to edge with hairline separators
  return (
    <div style={{ position: "absolute", inset: "3.5rem 0 0 0", display: "flex",
      flexDirection: "column", background: "var(--paper, #fff)" }}>
      <header style={{ display: "flex", gap: "0.75rem", alignItems: "baseline",
        flexWrap: "wrap", padding: "0.4rem 1rem", position: "relative",
        borderBottom: "1px solid rgba(0,0,0,0.08)" }}>
        <Link to={`/tenants/${slug}`}>← tenant</Link>
        <strong>Workspaces</strong>
        {tables !== null && tables.length > 0 && (
          <>
            <button type="button" data-new-join onClick={() => setJoin({ type: "inner" })}>
              join tables…
            </button>
            <button type="button" data-add-viewer onClick={addBlank}>
              + viewer
            </button>
          </>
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
        {join && (
          <JoinForm joined={joined} raw={raw} join={join}
            onJoinField={onJoinField} onJoinApply={onJoinApply}
            onJoinClose={() => setJoin(null)} />
        )}
      </header>
      <div style={{ flex: 1, minHeight: 0, overflowY: "auto", display: "grid",
        gridTemplateColumns: "1fr 1fr", gridAutoRows: "minmax(420px, 1fr)",
        gap: "1px", background: "rgba(0,0,0,0.08)" }}>
        {panels.map((panel) => (
          <Panel key={panel.id} panel={panel} maximized={panel.max} anyMax={anyMax}
            ensureTable={ensureTable}
            joined={joined} raw={raw} onPick={pickInPanel(panel.id)}
            registerViewer={(id, el) => {
              if (el) viewerRefs.current.set(id, el);
              else viewerRefs.current.delete(id);
            }}
            onRemove={() => setPanels((current) => current.filter((p) => p.id !== panel.id))}
            onMax={() => setPanels((current) => current.map((p) => (
              p.id === panel.id ? { ...p, max: !p.max } : p
            )))} />
        ))}
        {tables !== null && tables.length === 0 && (
          <div style={{ padding: "1rem", background: "var(--paper, #fff)" }}>
            <small>No extracts yet — run an extract for this tenant first, then
            come back to build workspaces over the joined tables.</small>
          </div>
        )}
        {panels.length === 0 && tables !== null && tables.length > 0 && (
          <Panel panel={{ id: "blank", table: null }} maximized={false} anyMax={false}
            ensureTable={ensureTable} joined={joined} raw={raw} onPick={pickFirst}
            registerViewer={() => {}} onRemove={() => {}} onMax={() => {}} />
        )}
      </div>
    </div>
  );
}
