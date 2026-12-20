#!/bin/sh
# Template /usr/share/nginx/html/config.js from CLERK_PUBLISHABLE_KEY.
# The SPA reads window.__APP_CONFIG__.clerkPublishableKey (src/main.jsx);
# dist ships a no-op config.js from frontend/public that this overwrites.
# An empty key renders the SPA's own "missing publishable key" message.
set -eu
cat > /usr/share/nginx/html/config.js <<EOF
window.__APP_CONFIG__ = { clerkPublishableKey: "${CLERK_PUBLISHABLE_KEY:-}" };
EOF
