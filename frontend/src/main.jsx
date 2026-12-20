import { useEffect, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ClerkProvider, SignedIn, SignedOut, SignIn, useAuth } from "@clerk/clerk-react";
import { BrowserRouter } from "react-router-dom";

import App from "./App";
import { setTokenGetter } from "./api";
import "./styles.css";

// Bridges the React auth context into the plain apiFetch module.
function AuthBridge() {
  const { getToken } = useAuth();
  useEffect(() => { setTokenGetter(() => getToken()); }, [getToken]);
  return null;
}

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
        <AuthBridge />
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
