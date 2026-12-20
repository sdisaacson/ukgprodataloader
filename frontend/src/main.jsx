import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ClerkProvider, SignedIn, SignedOut, SignIn } from "@clerk/clerk-react";
import { BrowserRouter } from "react-router-dom";

import "./styles.css";

const clerkPublishableKey =
  window.__APP_CONFIG__?.clerkPublishableKey ??
  import.meta.env.VITE_CLERK_PUBLISHABLE_KEY;

if (!clerkPublishableKey) {
  document.getElementById("root").innerHTML =
    '<p class="error">Clerk is not configured: set VITE_CLERK_PUBLISHABLE_KEY (dev) ' +
    "or serve /config.js (production).</p>";
} else {
  createRoot(document.getElementById("root")).render(
    <StrictMode>
      <ClerkProvider publishableKey={clerkPublishableKey}>
        <BrowserRouter>
          <SignedOut>
            <SignIn signUpForceRedirectUrl="/" fallbackRedirectUrl="/" />
          </SignedOut>
          <SignedIn>
            <App />
          </SignedIn>
        </BrowserRouter>
      </ClerkProvider>
    </StrictMode>
  );
}

function App() {
  return (
    <>
      <nav>
        <span className="brand">
          <span className="product">UKG Extracts Console</span>
        </span>
        <a href="/">Tenants</a>
        <a href="/settings">Settings</a>
      </nav>
      <main>
        <h1>UKG Extracts Console</h1>
        <p>SPA shell — pages arrive in the next tasks.</p>
      </main>
    </>
  );
}
