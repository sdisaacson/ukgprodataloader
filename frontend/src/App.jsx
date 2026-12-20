import { Routes, Route, Link } from "react-router-dom";
import { UserButton } from "@clerk/react";
import Tenants from "./pages/Tenants";
import NewTenant from "./pages/NewTenant";
import Tenant from "./pages/Tenant";
import Files from "./pages/Files";
import Viewer from "./pages/Viewer";
import Metrics from "./pages/Metrics";
import Settings from "./pages/Settings";

export default function App() {
  return (
    <>
      <nav>
        <span className="brand">
          <span className="product">UKG Extracts Console</span>
        </span>
        <Link to="/">Tenants</Link>
        <Link to="/settings">Settings</Link>
        <UserButton afterSignOutUrl="/" />
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<Tenants />} />
          <Route path="/tenants/new" element={<NewTenant />} />
          <Route path="/metrics" element={<Metrics />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/tenants/:slug" element={<Tenant />} />
          <Route path="/tenants/:slug/files" element={<Files />} />
          <Route path="/tenants/:slug/files/view" element={<Viewer />} />
          <Route
            path="*"
            element={
              <>
                <h1>Not found</h1>
                <p>
                  <Link to="/">Back to tenants</Link>
                </p>
              </>
            }
          />
        </Routes>
      </main>
    </>
  );
}
