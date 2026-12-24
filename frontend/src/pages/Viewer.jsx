import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { apiFetch, apiFetchRaw } from "../api";

// The perspective 5.12 assets are self-hosted by the backend at /files-static
// (the same no-bundler stack the previous viewer page used). Module scripts
// execute once per URL; the client import is cached in a promise.
let clientPromise = null;

function loadScript(src) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${src}"]`);
    if (existing) {
      if (existing.dataset.loaded === "true") resolve();
      else existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () => reject(new Error(`failed to load ${src}`)));
      return;
    }
    const s = document.createElement("script");
    s.type = "module";
    s.src = src;
    s.onload = () => { s.dataset.loaded = "true"; resolve(); };
    s.onerror = () => reject(new Error(`failed to load ${src}`));
    document.head.appendChild(s);
  });
}

function loadStylesheet(href) {
  if (document.querySelector(`link[href="${href}"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = href;
  document.head.appendChild(link);
}

function loadClient() {
  clientPromise ??= (async () => {
    loadStylesheet("/files-static/viewer/dist/css/themes.css");
    await loadScript("/files-static/viewer/dist/cdn/perspective-viewer.js");
    await loadScript("/files-static/viewer-datagrid/dist/cdn/perspective-viewer-datagrid.js");
    // charts plugin: registering it adds the chart views to the viewer's
    // plugin bar alongside the grid
    await loadScript("/files-static/viewer-charts/dist/cdn/perspective-viewer-charts.js");
    // variable specifier: the bundler must leave this runtime import alone
    const url = "/files-static/client/dist/cdn/perspective.js";
    return await import(/* @vite-ignore */ url);
  })();
  return clientPromise;
}

export default function Viewer() {
  const { slug } = useParams();
  const [params] = useSearchParams();
  const file = params.get("file") || "";
  const viewerRef = useRef(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        await loadClient();
        const meta = await apiFetch(
          `/api/tenants/${slug}/files/view-meta?file=${encodeURIComponent(file)}`);
        const response = await apiFetchRaw(
          `/api/tenants/${slug}/files/data?file=${encodeURIComponent(file)}`);
        if (!response.ok) throw new Error(`failed to load (${response.status})`);
        const buffer = await response.arrayBuffer();
        if (cancelled) return;

        // worker → named table → viewer.load → restore with the
        // server-computed per-column styles
        const perspective = await loadClient();
        const worker = await perspective.worker();
        await worker.table(buffer, { name: "extract" });
        const viewer = viewerRef.current;
        await viewer.load(worker);
        try {
          await viewer.restore({ table: "extract", columns_config: meta.columns });
        } catch {
          await viewer.restore({ table: "extract" });
        }
      } catch (e) {
        if (!cancelled) setError(String(e).slice(0, 160));
      }
    })();
    return () => { cancelled = true; };
  }, [slug, file]);

  return (
    <>
      <header style={{ display: "flex", gap: "1rem", alignItems: "center", padding: "0.75rem 1.5rem" }}>
        <Link to={`/tenants/${slug}/files`}>← files</Link>
        <strong>{file}</strong>
        {error && <span className="error">{error}</span>}
      </header>
      <perspective-viewer ref={viewerRef}
        style={{ position: "absolute", inset: "3.5rem 0 0 0", width: "100%", height: "calc(100% - 3.5rem)" }} />
    </>
  );
}
