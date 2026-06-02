#!/bin/sh
# Inject custom saffron theme CSS into LibreChat's index.html at startup
INDEX_FILE="/app/client/dist/index.html"
if [ -f "$INDEX_FILE" ] && ! grep -q "custom-theme.css" "$INDEX_FILE"; then
  sed -i 's|</head>|<link rel="stylesheet" href="/custom-theme.css"></head>|' "$INDEX_FILE"
  echo "[BhagvadGPT] Saffron theme injected successfully."
fi
exec npm run backend
