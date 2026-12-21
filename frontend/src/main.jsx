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

// Techne Path brand (techne-path_brand-style-guide.html v1.0): white card on
// the Paper wall, Ink text (13.5:1), Slate secondary text (5.5:1), Forge Amber
// CTAs with Ink labels (4.8:1), Chalk hairlines, Blueprint focus ring.
const clerkAppearance = {
  variables: {
    fontFamily:
      "'IBM Plex Sans', system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
    colorPrimary: "#D97D2E",
    colorPrimaryForeground: "#1B2A41",
    colorForeground: "#1B2A41",
    colorMutedForeground: "#55677A",
    colorBackground: "#FFFFFF",
    colorInput: "#FFFFFF",
    colorInputForeground: "#1B2A41",
    colorBorder: "#E6E0D6",
    colorMuted: "#FAF7F2",
    colorRing: "#3D6A94",
    colorDanger: "#b91c1c",
    borderRadius: "6px",
  },
  options: {
    logoImageUrl: "/techne-path-logo.png",
  },
};

if (!clerkPublishableKey) {
  document.getElementById("root").innerHTML =
    '<p class="error">Clerk is not configured: set VITE_CLERK_PUBLISHABLE_KEY (dev) ' +
    "or serve /config.js (production).</p>";
} else {
  createRoot(document.getElementById("root")).render(
    <StrictMode>
      <ClerkProvider appearance={clerkAppearance} publishableKey={clerkPublishableKey}>
        <AuthBridge />
        <BrowserRouter>
          <Show when="signed-out">
            <div className="auth-shell">
              <SignIn signUpForceRedirectUrl="/" fallbackRedirectUrl="/" />
            </div>
          </Show>
          <Show when="signed-in">
            <App />
          </Show>
        </BrowserRouter>
      </ClerkProvider>
    </StrictMode>
  );
}
