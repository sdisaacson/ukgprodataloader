import { Routes, Route, Link } from "react-router-dom";
import { UserButton } from "@clerk/react";
import Tenants from "./pages/Tenants";
import NewTenant from "./pages/NewTenant";
import Tenant from "./pages/Tenant";
import Files from "./pages/Files";
import Viewer from "./pages/Viewer";
import Workspaces from "./pages/Workspaces";
import Metrics from "./pages/Metrics";
import Settings from "./pages/Settings";
import Help from "./pages/Help";
import { RoleProvider, useRole } from "./roles";

function RequiresAdmin({ children }) {
  const { role } = useRole();
  if (role === "loading") return null;
  if (role !== "admin") {
    return (
      <>
        <h1>Admins only</h1>
        <p>
          <Link to="/">Back to tenants</Link>
        </p>
      </>
    );
  }
  return children;
}

function NoAccess() {
  return (
    <>
      <h1>No access assigned</h1>
      <p>
        Your account has not been granted a role on this console. Ask an
        administrator to assign you under Settings &rarr; Access.
      </p>
    </>
  );
}

function Shell() {
  const { role } = useRole();
  if (role === "loading") return null;
  if (role === "none") return <NoAccess />;
  return (
    <>
      <nav>
        <span className="brand">
          <span className="product">UKG Extracts Console</span>
        </span>
        <Link to="/">Tenants</Link>
        <Link to="/help">Help</Link>
        {role === "admin" && <Link to="/settings">Settings</Link>}
        <UserButton afterSignOutUrl="/" />
      </nav>
      <main>
        <Routes>
          <Route path="/" element={<Tenants />} />
          <Route
            path="/tenants/new"
            element={
              <RequiresAdmin>
                <NewTenant />
              </RequiresAdmin>
            }
          />
          <Route path="/metrics" element={<Metrics />} />
          <Route
            path="/settings"
            element={
              <RequiresAdmin>
                <Settings />
              </RequiresAdmin>
            }
          />
          <Route path="/tenants/:slug" element={<Tenant />} />
          <Route path="/help" element={<Help />} />
          <Route path="/tenants/:slug/files" element={<Files />} />
          <Route path="/tenants/:slug/files/view" element={<Viewer />} />
          <Route path="/tenants/:slug/workspaces" element={<Workspaces />} />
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

export default function App() {
  return (
    <RoleProvider>
      <Shell />
    </RoleProvider>
  );
}
