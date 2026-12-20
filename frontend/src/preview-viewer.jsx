// Dev-only: renders the real Viewer page against fixture endpoints.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { MemoryRouter } from "react-router-dom";
import Viewer from "./pages/Viewer";
import "./styles.css";

const realFetch = window.fetch;
window.fetch = (path, opts) => {
  const p = String(path);
  if (p.includes("view-meta")) {
    return Promise.resolve(new Response(JSON.stringify({
      columns: {
        company: { fg_mode: "color", fg_color: "#60a5fa" },
        gross: { fg_mode: "color", fg_color: "#60a5fa" },
        net: { fg_mode: "color", fg_color: "#60a5fa" },
        pay_date: { fg_mode: "color", fg_color: "#60a5fa" },
      },
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
  }
  if (p.includes("files/data")) {
    return realFetch("/fixture.arrow", opts).then((r) =>
      new Response(r.body, { status: 200, headers: { "Content-Type": "application/vnd.apache.arrow.file" } }));
  }
  return realFetch(path, opts);
};

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <MemoryRouter initialEntries={["/tenants/demo/files/view?file=fixture.csv"]}>
      <Viewer />
    </MemoryRouter>
  </StrictMode>
);
