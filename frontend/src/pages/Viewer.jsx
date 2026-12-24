import { useEffect, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { apiFetch, apiFetchRaw } from "../api";
import { loadClient } from "../perspective";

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
