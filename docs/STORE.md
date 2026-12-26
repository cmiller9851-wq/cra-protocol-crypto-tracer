# Store listing draft (not submitted)

Owner approval to proceed was recorded on 2026-12-25. Apple Developer, Google Play, Expo, and signing credentials are still absent from this environment, so store submission cannot be completed here.

## Shared

- Name: QPS CRA Crypto Tracer
- Short description: Trace public Bitcoin and Ethereum addresses and transactions. No wallet, no custody, no signing.
- Category: Utilities / Finance reference (investigation aid)
- Privacy policy URL: https://tracer-api.quickprompt.solutions/privacy
- Account deletion URL: https://tracer-api.quickprompt.solutions/delete-account
- Support: info@quickprompt.solutions
- Age: 17+ recommended because blockchain investigation content can reference illicit-finance heuristics
- Account deletion: in-app Settings and website

## Apple App Store

- Bundle ID: `solutions.quickprompt.cratracer`
- Encryption: ITSAppUsesNonExemptEncryption = false
- Camera usage string included
- Review notes: public-chain explorer/investigator; no IAP in this build; no login required for basic tracing; demo data is never shown as live evidence
- TestFlight: blocked until Apple credentials and macOS/EAS iOS build are authorized

## Google Play

- Application ID: `solutions.quickprompt.cratracer`
- Internal testing artifact: Android App Bundle via EAS production profile after approval
- Financial features declaration: owner must file in Play Console. This app does not custody, exchange, or transfer crypto.
- Data safety: addresses queried; optional local token; no sale of data

## Assets prepared

- `mobile/assets/icon.png`
- Adaptive Android icons
- Screenshots should be captured from the running app after a live trace; do not use fabricated balances

## Signing

- iOS: EAS-managed or owner certificates; not generated here
- Android: EAS can generate a keystore after owner login; no keystore is stored in git
