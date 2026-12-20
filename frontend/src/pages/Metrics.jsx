import { useSearchParams } from "react-router-dom";

export default function Metrics() {
  const [params] = useSearchParams();
  const tenant = (params.get("tenant") || "").trim();
  const src = tenant ? `/metrics?tenant=${encodeURIComponent(tenant)}` : "/metrics";
  return (
    <iframe
      src={src}
      title="Metrics"
      style={{ position: "fixed", inset: "3.2rem 0 0 0", width: "100%", height: "calc(100% - 3.2rem)", border: 0 }}
    />
  );
}
