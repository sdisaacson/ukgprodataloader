// Dev-only design preview: renders the real Files page against fixture data
// (no Clerk, no backend). Remove when the design settles.
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Link } from "react-router-dom";
import Files from "./pages/Files";
import "./styles.css";

const KB = 1024;
const FILES = [
  { table: "company_pay_statements", name: "company_pay_statements.00000.CABIWK.p0001.jsonl", rel: "company_pay_statements/company_pay_statements.00000.CABIWK.p0001.jsonl", size: 4523123 },
  { table: "company_pay_statements", name: "company_pay_statements.00001.CABIWK.p0002.jsonl", rel: "x2", size: 4812210 },
  { table: "company_pay_statements", name: "company_pay_statements.00002.CABIWK.p0003.jsonl", rel: "x3", size: 4409887 },
  { table: "employee_compensation_details", name: "employee_compensation_details.csv", rel: "employee_compensation_details/employee_compensation_details.csv", size: 812345 },
  { table: "pay_register", name: "pay_register.csv", rel: "pay_register/pay_register.csv", size: 15312345 },
  { table: "paygroup_payperiods", name: "paygroup_payperiods.csv", rel: "paygroup_payperiods/paygroup_payperiods.csv", size: 23125 },
];

const realFetch = window.fetch;
window.fetch = (path, opts) => {
  if (String(path).includes("/api/tenants/")) {
    return Promise.resolve(new Response(JSON.stringify({
      files: FILES,
      batches: [{
        batch_id: "20261219T205819Z",
        created_at: "2026-12-19T20:58:19.942043+00:00",
        archives: [
          { name: "company_pay_statements.zip", bytes: 4612301 },
          { name: "pay_register.zip", bytes: 3945012 },
        ],
      }],
      compress: { state: "done", batch_id: "20261219T205819Z", tables: ["company_pay_statements", "pay_register"], emailed: false, email_error: null, reason: null },
      passphrase: "De679J2IWsl02DEj_VBhACG4VtUpQFA6",
      smtp_ready: false,
      contact_email: "billing@customer.example",
    }), { status: 200, headers: { "Content-Type": "application/json" } }));
  }
  return realFetch(path, opts);
};

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <BrowserRouter>
      <nav>
        <span className="brand">
          <span className="product">UKG Extracts Console</span>
        </span>
        <Link to="/">Tenants</Link>
        <Link to="/settings">Settings</Link>
      </nav>
      <main>
        <Files />
      </main>
    </BrowserRouter>
  </StrictMode>
);
