import { Routes, Route, Link } from "react-router-dom";
import { UserButton } from "@clerk/clerk-react";
import Tenants from "./pages/Tenants";
import NewTenant from "./pages/NewTenant";
import Tenant from "./pages/Tenant";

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
          <Route path="/tenants/:slug" element={<Tenant />} />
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
