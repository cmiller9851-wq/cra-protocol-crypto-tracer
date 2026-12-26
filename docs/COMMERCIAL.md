# Commercial evaluation

## Existing QPS systems

- Paid tracer checkout: https://quickprompt.solutions/tracer
- Web plans and Stripe hosted checkout: https://quickprompt.solutions/plans
- Atlas health reports Stripe enabled for the social/governance platform
- Governed API list price is published on the QPS site

## Store rules applied

Apple Guideline 3.1.1 requires In-App Purchase to unlock digital features inside an iOS app. Google Play Billing is required for digital goods in the Play Store. The mobile client does not embed Stripe checkout. It accepts a professional license key issued after website payment.

This app is public-chain analysis. It is not a wallet, exchange, or custodial service. Google Play Financial features declaration should be completed by the account owner at submission time. Recommended starting declaration: the app does not provide wallet, exchange, payments, or trading; it displays public-chain investigation data. Owner confirmation is required before that form is filed.

## Tiers in this build

| Tier | Status |
| --- | --- |
| Free basic tracing | Implemented, no registration required |
| Professional investigations (saved cases, reports, watchlists, alerts) | Paid website license: $49/month or $490/year |
| Enterprise licensing / API | Documented against existing QPS quote/API channels; not sold in-app |

Checkout uses Stripe hosted payment links on the live QuickPrompt account. Automatic tax is off, matching the other live QuickPrompt payment links. Fulfillment is a signed Stripe webhook on `https://tracer-api.quickprompt.solutions/api/v1/stripe/webhook`. The success page claims the license once from the checkout session id.

IAP is **not** activated. Store billing stays off until App Store Connect / Play Console products exist.
