import { useEffect, StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { ClerkProvider, Show, SignIn, useAuth } from "@clerk/react";
import { BrowserRouter } from "react-router-dom";

import App from "./App";
import { setTokenGetter } from "./api";
import "./styles.css";

// Bridges the React auth context into the plain apiFetch module, and keeps
// a __session cookie in sync for the cookie-gated surfaces the SPA can't
// attach Bearer headers to (the marimo metrics iframe and its websocket).
function AuthBridge() {
  const { getToken } = useAuth();
  useEffect(() => {
    setTokenGetter(() => getToken());

    const syncSessionCookie = async () => {
      try {
        const token = await getToken();
        if (token) document.cookie = `__session=${token}; path=/; samesite=lax`;
      } catch {
        // token unavailable (loading/sign-out): leave the cookie as-is
      }
    };
    syncSessionCookie();
    const id = setInterval(syncSessionCookie, 30000);
    return () => clearInterval(id);
  }, [getToken]);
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
          <Show when="signed-out">
            <SignIn signUpForceRedirectUrl="/" fallbackRedirectUrl="/" />
          </Show>
          <Show when="signed-in">
            <App />
          </Show>
        </BrowserRouter>
      </ClerkProvider>
    </StrictMode>
  );
}
