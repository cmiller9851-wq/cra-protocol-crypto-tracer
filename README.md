# CRA Protocol Automated Crypto Tracing Solution

<!-- QuickPrompt Solutions CTA -->
<p align="center">
  <a href="https://quickprompt.solutions/tracer?utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_tracer"><img alt="Crypto Tracer Professional $49/mo" src="https://img.shields.io/badge/Crypto%20Tracer-%2449%2Fmo-f4bc4f?style=for-the-badge"></a>
  <a href="https://quickprompt.solutions/tracer?utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_tracer_annual"><img alt="Crypto Tracer Professional $490/year" src="https://img.shields.io/badge/Crypto%20Tracer-%24490%2Fyear-0f0c29?style=for-the-badge"></a>
  <a href="https://quickprompt.solutions/go/api?utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_api"><img alt="Metered Governed API $0.25 per run" src="https://img.shields.io/badge/Metered%20API-%240.25%2Frun-2ea44f?style=for-the-badge"></a>
</p>

> **QuickPrompt Solutions**: [Crypto Tracer Professional, $49/mo](https://buy.stripe.com/14AdR3c5lbFsg8ga7e8IU15?client_reference_id=src_gh_cra-protocol-crypto-tracer_pro&utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_tracer) · [Crypto Tracer Professional, $490/year](https://buy.stripe.com/bJe9AN9Xd24S4pybbi8IU16?client_reference_id=src_gh_cra-protocol-crypto-tracer_annual&utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_tracer_annual) · [Product page](https://quickprompt.solutions/tracer) · [Metered Governed API, $0.25/run](https://quickprompt.solutions/go/api?utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_api) · [Public proof](https://quickprompt.solutions/proof?utm_source=github&utm_medium=readme&utm_campaign=cra-protocol-crypto-tracer&utm_content=readme_proof)


## Project Goal
To develop a superior, automated, and scalable crypto tracing solution that leverages a Graph Database (Neo4j) and advanced graph heuristics to provide instantaneous, actionable intelligence, dramatically outperforming manual investigation processes.

## Architecture Overview
The solution is built on a modular Python stack designed for maximum speed and analytic depth:
1.  **Data Layer:** Neo4j Graph Database for high-speed, relational data storage.
2.  **Ingestion & Intelligence:** The Core Tracing Logic handles data loading, entity attribution, and continuous risk scoring.
3.  **Analysis Engine:** Advanced Cypher algorithms for detecting sophisticated obfuscation techniques, including **Peel Chain Detection** and **Mixer Correlation Analysis**.
4.  **Presentation Layer:** A Flask REST API exposing trace results structured as standard **Nodes/Edges** for front-end graph visualization.

## Setup Instructions

### 1. Prerequisites
* Python 3.8+
* Docker (Recommended for Neo4j)
* Access to a running Neo4j instance (Default: bolt://localhost:7687)

### 2. Neo4j Setup (using Docker)
```bash
docker run \
    --name neo4j-tracer \
    -p 7474:7474 -p 7687:7687 \
    -e NEO4J_AUTH=neo4j/your_strong_password \
    neo4j:5.0

NOTE: Change your_strong_password and update the configuration within tracer_core.py accordingly.
3. Application Setup
# Clone the repository
git clone [https://github.com/your-username/cra-protocol-crypto-tracer.git](https://github.com/your-username/cra-protocol-crypto-tracer.git)
cd cra-protocol-crypto-tracer

# Install dependencies
pip install -r requirements.txt

# Run the API
python app.py

API Endpoints
 * Trace Initiation (Visualization Ready): /api/v1/trace_graph?start_address=<hash>
 * Mixer Analysis Correlation: /api/v1/analyze_mixer?source_address=<hash>&mixer_name=<name>
 * Address Intelligence: /api/v1/address/<hash>
 * Public search: /api/v1/search?q=<address-or-tx>
 * Transaction lookup: /api/v1/tx/<hash>
 * Networks: /api/v1/networks
 * Optional tenant session: POST /api/v1/session
 * Account deletion: DELETE /api/v1/account

If `NEO4J_PASSWORD` is unset, the API uses live public-chain providers (Bitcoin via Blockstream/mempool.space, Ethereum via PublicNode/Cloudflare/Routescan/Ethplorer). Demo seed data is never returned as live evidence.

## Mobile app

Shared React Native / Expo client: `mobile/`.

```bash
# terminal 1
python app.py

# terminal 2
cd mobile
npm ci
npx expo start
```

Set `EXPO_PUBLIC_API_BASE` to the authorized tracer API. The production host is `https://tracer-api.quickprompt.solutions`. The mobile client never receives Neo4j credentials.

See `docs/DEPLOY.md`, `docs/STORE.md`, `docs/PRIVACY.md`, and `docs/ROLLBACK.md`. Store submission still requires Expo, Apple, and Google Play credentials.


