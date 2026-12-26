# Dependency inventory

## Backend (`requirements.txt`)

- flask
- neo4j
- pytest

Python standard library is used for HTTP (`urllib`) so provider credentials are unnecessary for the public endpoints currently wired.

## Mobile (`mobile/package.json`)

See `mobile/package-lock.json` for exact resolved versions. Direct dependencies:

- expo ~58.1.5
- react 19.3.0
- react-native 0.88.2
- expo-camera
- expo-secure-store
- expo-sharing
- expo-clipboard
- expo-file-system
- expo-haptics
- expo-status-bar
- @react-native-async-storage/async-storage
- @react-native-community/netinfo
- react-native-svg
- react-native-web / react-dom (web verification)

No Stripe SDK, no wallet SDK, no Neo4j driver in the mobile client.

## Production Worker (`workers/qps-cra-tracer`)

The production API is a Cloudflare Worker with a D1 binding. It uses the Workers runtime `fetch` and Web Crypto APIs only. No extra npm runtime dependencies are required to serve the tracer API.
