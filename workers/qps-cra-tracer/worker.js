/**
 * QPS CRA Crypto Tracer production API.
 * Public-chain analysis only. No custody, signing, or demo evidence.
 */
const USER_AGENT = "QPS-CRA-Crypto-Tracer/1.0 (public-chain analysis; no custody)";
const BTC_PRIMARY = "https://blockstream.info/api";
const BTC_CORROBORATE = "https://mempool.space/api";
const ETH_RPC_PRIMARY = "https://ethereum.publicnode.com";
const ETH_RPC_CORROBORATE = "https://cloudflare-eth.com";
const ETH_HISTORY = "https://api.routescan.io/v2/network/mainnet/evm/1/etherscan/api";
const ETH_BALANCE_CORROBORATE = "https://api.ethplorer.io";

const BTC_ADDRESS_RE = /^(?:[13][a-km-zA-HJ-NP-Z1-9]{25,34}|bc1[ac-hj-np-z02-9]{11,71})$/;
const ETH_ADDRESS_RE = /^0x[a-fA-F0-9]{40}$/;
const BTC_TX_RE = /^[a-fA-F0-9]{64}$/;
const ETH_TX_RE = /^0x[a-fA-F0-9]{64}$/;
const HEX_PRIVKEY_RE = /^(?:0x)?[a-fA-F0-9]{64}$/;
const WIF_RE = /^[5KL][1-9A-HJ-NP-Za-km-z]{50,51}$/;
const SEED_WORD_RE = /^[a-z]+(?:\s+[a-z]+){11,23}$/;

class QueryRejected extends Error {}
class ChainClientError extends Error {}

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...extraHeaders },
  });
}

function html(body, status = 200) {
  return new Response(body, {
    status,
    headers: { "Content-Type": "text/html; charset=utf-8" },
  });
}

function applySecurityHeaders(resp, request, env) {
  const headers = new Headers(resp.headers);
  headers.set("X-Content-Type-Options", "nosniff");
  headers.set("X-Frame-Options", "DENY");
  headers.set("Referrer-Policy", "no-referrer");
  headers.set("Cache-Control", "no-store");
  headers.set("Permissions-Policy", "camera=(self), microphone=()");
  headers.set("Access-Control-Allow-Origin", env.CORS_ALLOW_ORIGIN || "*");
  headers.set("Access-Control-Allow-Headers", "Authorization, Content-Type, X-Tenant-Token");
  headers.set("Access-Control-Allow-Methods", "GET, POST, DELETE, OPTIONS");
  headers.set("Strict-Transport-Security", "max-age=31536000; includeSubDomains");
  headers.set("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
  return new Response(resp.body, { status: resp.status, headers });
}

function clientIp(request) {
  return (request.headers.get("CF-Connecting-IP") || request.headers.get("X-Forwarded-For") || "unknown")
    .split(",")[0]
    .trim()
    .slice(0, 64);
}

function redact(value) {
  return String(value)
    .replace(/(bearer\s+)[a-z0-9._\-]+/gi, "$1[redacted]")
    .replace(/[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}/gi, "[redacted-email]")
    .replace(/\b(?:0x)?[a-fA-F0-9]{32,}\b/g, (m) => `${m.slice(0, 10)}…${m.slice(-4)}`);
}

async function sha256Hex(text) {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function hashToken(token, env) {
  const pepper = env.TOKEN_PEPPER;
  if (!pepper) throw new Error("TOKEN_PEPPER missing");
  return sha256Hex(`${pepper}:${token}`);
}

function newToken() {
  const bytes = new Uint8Array(32);
  crypto.getRandomValues(bytes);
  let bin = "";
  for (const b of bytes) bin += String.fromCharCode(b);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

function timingSafeEqual(a, b) {
  if (a.length !== b.length) return false;
  let out = 0;
  for (let i = 0; i < a.length; i += 1) out |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return out === 0;
}

function extractBearer(request) {
  const header = request.headers.get("Authorization") || "";
  if (header.toLowerCase().startsWith("bearer ")) return header.slice(7).trim() || null;
  const tenant = (request.headers.get("X-Tenant-Token") || "").trim();
  return tenant || null;
}

function sanitizeQuery(raw) {
  if (raw == null) throw new QueryRejected("Missing query");
  const text = String(raw).trim();
  if (!text) throw new QueryRejected("Empty query");
  if (text.length > 128) throw new QueryRejected("Query exceeds maximum length");
  if ([...text].some((ch) => ch.charCodeAt(0) < 32)) throw new QueryRejected("Query contains control characters");
  const lowered = text.toLowerCase();
  if (lowered.includes("private") || lowered.includes("mnemonic") || lowered.includes("seed phrase")) {
    throw new QueryRejected("Secret material is not accepted");
  }
  if (SEED_WORD_RE.test(lowered)) throw new QueryRejected("Seed phrases are not accepted");
  if (WIF_RE.test(text)) throw new QueryRejected("Private keys are not accepted");
  return text;
}

function classifyQuery(raw) {
  const text = sanitizeQuery(raw);
  if (ETH_ADDRESS_RE.test(text)) return ["address", "ethereum", text.toLowerCase()];
  if (ETH_TX_RE.test(text)) return ["transaction", "ethereum", text.toLowerCase()];
  if (BTC_ADDRESS_RE.test(text)) return ["address", "bitcoin", text];
  if (BTC_TX_RE.test(text) && !text.toLowerCase().startsWith("0x")) return ["transaction", "bitcoin", text.toLowerCase()];
  if (HEX_PRIVKEY_RE.test(text) && !text.toLowerCase().startsWith("0x")) return ["transaction", "bitcoin", text.toLowerCase()];
  throw new QueryRejected("Unrecognized public address or transaction hash");
}

function requireAddress(raw) {
  const [kind, chain, normalized] = classifyQuery(raw);
  if (kind !== "address") throw new QueryRejected("Expected a public wallet address");
  return [chain, normalized];
}

async function httpJson(url, payload) {
  const headers = { "User-Agent": USER_AGENT, Accept: "application/json" };
  const init = { headers };
  if (payload) {
    headers["Content-Type"] = "application/json";
    init.method = "POST";
    init.body = JSON.stringify(payload);
  }
  let resp;
  try {
    resp = await fetch(url, init);
  } catch {
    throw new ChainClientError("Provider unreachable");
  }
  if (!resp.ok) throw new ChainClientError(`HTTP ${resp.status} from provider`);
  const raw = await resp.text();
  if (!raw) throw new ChainClientError(`Empty response from ${url}`);
  try {
    return JSON.parse(raw);
  } catch {
    throw new ChainClientError("Provider returned non-JSON");
  }
}

async function rpc(url, method, params) {
  const body = await httpJson(url, { jsonrpc: "2.0", id: 1, method, params });
  if (body.error) throw new ChainClientError("RPC error");
  return body.result;
}

function iso(ts) {
  if (!ts) return null;
  return new Date(Number(ts) * 1000).toISOString().replace(/\.\d{3}Z$/, "Z");
}

function finding(extra) {
  return { relationship: "observed", confidence: "high", ownership_inferred: false, ...extra };
}

function hexToBigInt(value) {
  if (!value) return 0n;
  return BigInt(value);
}

function hexToInt(value) {
  if (!value) return 0;
  return Number.parseInt(value, 16);
}

function formatEth(wei) {
  let n = BigInt(wei);
  const sign = n < 0n ? "-" : "";
  if (n < 0n) n = -n;
  const whole = n / 10n ** 18n;
  const frac = n % 10n ** 18n;
  const fracS = frac.toString().padStart(18, "0").replace(/0+$/, "");
  return fracS ? `${sign}${whole}.${fracS}` : `${sign}${whole}`;
}

function normalizeBtcTx(tx, focus) {
  const status = tx.status || {};
  const vinAddrs = [];
  const vout = [];
  for (const vin of tx.vin || []) {
    const prev = vin.prevout || {};
    const addr = prev.scriptpubkey_address;
    const val = Number(prev.value || 0);
    if (addr) vinAddrs.push({ address: addr, satoshis: val });
  }
  for (const out of tx.vout || []) {
    vout.push({ address: out.scriptpubkey_address, satoshis: Number(out.value || 0) });
  }
  const transfers = [];
  for (const src of vinAddrs) {
    for (const dst of vout) {
      if (!dst.address) continue;
      transfers.push({
        from: src.address,
        to: dst.address,
        satoshis: dst.satoshis,
        asset: "BTC",
        relationship: "observed",
      });
    }
  }
  return {
    txid: tx.txid,
    chain: "bitcoin",
    confirmed: Boolean(status.confirmed),
    block_height: status.block_height,
    block_hash: status.block_hash,
    timestamp: iso(status.block_time),
    fee_satoshis: tx.fee,
    inputs: vinAddrs,
    outputs: vout,
    transfers,
    focus_address: focus || null,
    source: "blockstream.info",
    relationship: "observed",
    confidence: status.confirmed ? "high" : "medium",
    ownership_inferred: false,
  };
}

async function btcAddress(address) {
  const primary = await httpJson(`${BTC_PRIMARY}/address/${address}`);
  let corroboration = null;
  let corroborationError = null;
  try {
    corroboration = await httpJson(`${BTC_CORROBORATE}/address/${address}`);
  } catch (err) {
    corroborationError = String(err.message || err);
  }
  const stats = primary.chain_stats || {};
  const funded = Number(stats.funded_txo_sum || 0);
  const spent = Number(stats.spent_txo_sum || 0);
  const balance = funded - spent;
  const sources = [{ name: "blockstream.info", url: `${BTC_PRIMARY}/address/${address}` }];
  let confidence = "high";
  const notes = [];
  if (corroboration) {
    const cstats = corroboration.chain_stats || {};
    sources.push({ name: "mempool.space", url: `${BTC_CORROBORATE}/address/${address}` });
    if (Number(cstats.funded_txo_sum || 0) !== funded || Number(cstats.spent_txo_sum || 0) !== spent) {
      confidence = "medium";
      notes.push("Independent BTC sources disagree on chain stats");
    } else {
      notes.push("Independent BTC sources agree on chain stats");
    }
  } else if (corroborationError) {
    confidence = "medium";
    notes.push("Corroborating BTC source unavailable");
  }
  const txs = [];
  try {
    const rawTxs = await httpJson(`${BTC_PRIMARY}/address/${address}/txs`);
    for (const tx of rawTxs.slice(0, 25)) txs.push(normalizeBtcTx(tx, address));
  } catch {
    notes.push("Transaction history unavailable from primary BTC source");
    confidence = "medium";
  }
  return {
    query_type: "address",
    chain: "bitcoin",
    address,
    balance: {
      asset: "BTC",
      satoshis: balance,
      btc: (balance / 1e8).toFixed(8),
      funded_satoshis: funded,
      spent_satoshis: spent,
      tx_count: Number(stats.tx_count || 0),
    },
    transactions: txs,
    sources,
    confidence,
    notes,
    observed_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    demo_data: false,
    ownership_inferred: false,
    finding: finding({
      source: "blockstream.info",
      chain: "bitcoin",
      confirmation_status: "confirmed_chain_stats",
      confidence,
    }),
  };
}

async function btcTransaction(txid) {
  const tx = await httpJson(`${BTC_PRIMARY}/tx/${txid}`);
  let corroboration = null;
  const notes = [];
  let confidence = "high";
  try {
    corroboration = await httpJson(`${BTC_CORROBORATE}/tx/${txid}`);
  } catch {
    notes.push("Corroborating BTC source unavailable");
    confidence = "medium";
  }
  if (corroboration && corroboration.txid !== tx.txid) {
    confidence = "medium";
    notes.push("Independent BTC sources disagree on txid");
  } else if (corroboration) {
    notes.push("Independent BTC sources agree on txid");
  }
  const normalized = normalizeBtcTx(tx);
  return {
    query_type: "transaction",
    chain: "bitcoin",
    transaction: normalized,
    sources: [
      { name: "blockstream.info", url: `${BTC_PRIMARY}/tx/${txid}` },
      { name: "mempool.space", url: `${BTC_CORROBORATE}/tx/${txid}` },
    ],
    confidence: normalized.confirmed ? confidence : "medium",
    notes,
    observed_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    demo_data: false,
    ownership_inferred: false,
    finding: finding({
      source: "blockstream.info",
      chain: "bitcoin",
      timestamp: normalized.timestamp,
      confirmation_status: normalized.confirmed ? "confirmed" : "unconfirmed",
      confidence,
    }),
  };
}

function normalizeEthHistoryItem(item) {
  const ts = Number(item.timeStamp || 0);
  const confirmed = Boolean(item.blockNumber);
  return {
    txid: item.hash,
    chain: "ethereum",
    from: (item.from || "").toLowerCase(),
    to: (item.to || "").toLowerCase() || null,
    value_wei: String(item.value || "0"),
    confirmed,
    block_height: Number(item.blockNumber || 0) || null,
    timestamp: iso(ts),
    success: item.txreceipt_status !== "0" && item.isError !== "1",
    source: "routescan.io",
    relationship: "observed",
    confidence: confirmed ? "high" : "medium",
    ownership_inferred: false,
    transfers: [{
      from: (item.from || "").toLowerCase(),
      to: (item.to || "").toLowerCase() || null,
      wei: String(item.value || "0"),
      asset: "ETH",
      relationship: "observed",
    }],
  };
}

async function ethAddress(address) {
  const checksum = address.toLowerCase();
  const primaryHex = await rpc(ETH_RPC_PRIMARY, "eth_getBalance", [checksum, "latest"]);
  const notes = [];
  let confidence = "high";
  const sources = [{ name: "ethereum.publicnode.com", method: "eth_getBalance" }];
  const corroborating = {};
  try {
    corroborating["cloudflare-eth.com"] = await rpc(ETH_RPC_CORROBORATE, "eth_getBalance", [checksum, "latest"]);
    sources.push({ name: "cloudflare-eth.com", method: "eth_getBalance" });
  } catch {
    notes.push("Corroborating ETH RPC unavailable");
    confidence = "medium";
  }
  let explorerRaw = null;
  try {
    const explorer = await httpJson(`${ETH_BALANCE_CORROBORATE}/getAddressInfo/${checksum}?apiKey=freekey`);
    explorerRaw = String((explorer.ETH || {}).rawBalance);
    sources.push({ name: "ethplorer.io", method: "getAddressInfo" });
  } catch {
    notes.push("ETH explorer corroboration unavailable");
    if (confidence === "high") confidence = "medium";
  }
  const primaryWei = hexToBigInt(primaryHex);
  for (const [name, hexval] of Object.entries(corroborating)) {
    if (hexToBigInt(hexval) !== primaryWei) {
      confidence = "medium";
      notes.push(`Independent ETH RPC ${name} disagrees on balance`);
    } else {
      notes.push(`Independent ETH RPC ${name} agrees on balance`);
    }
  }
  if (explorerRaw != null) {
    if (explorerRaw !== String(primaryWei)) {
      confidence = "medium";
      notes.push("Ethplorer balance disagrees with RPC");
    } else {
      notes.push("Ethplorer balance agrees with RPC");
    }
  }
  const nonceHex = await rpc(ETH_RPC_PRIMARY, "eth_getTransactionCount", [checksum, "latest"]);
  const txs = [];
  try {
    const history = await httpJson(
      `${ETH_HISTORY}?module=account&action=txlist&address=${checksum}&page=1&offset=25&sort=desc`,
    );
    sources.push({ name: "routescan.io", method: "account.txlist" });
    if (history.status === "1") {
      for (const item of history.result || []) txs.push(normalizeEthHistoryItem(item));
    } else {
      notes.push("ETH history provider returned no transactions");
    }
  } catch {
    notes.push("ETH transaction history unavailable");
    confidence = "medium";
  }
  const latestBlock = hexToInt(await rpc(ETH_RPC_PRIMARY, "eth_blockNumber", []));
  return {
    query_type: "address",
    chain: "ethereum",
    address: checksum,
    balance: {
      asset: "ETH",
      wei: primaryWei.toString(),
      eth: formatEth(primaryWei),
      nonce: hexToInt(nonceHex),
      as_of_block: latestBlock,
    },
    transactions: txs,
    sources,
    confidence,
    notes,
    observed_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    demo_data: false,
    ownership_inferred: false,
    finding: finding({
      source: "ethereum.publicnode.com",
      chain: "ethereum",
      confirmation_status: `latest_block_${latestBlock}`,
      confidence,
    }),
  };
}

async function ethTransaction(txid) {
  const tx = await rpc(ETH_RPC_PRIMARY, "eth_getTransactionByHash", [txid]);
  if (!tx) throw new ChainClientError("Transaction not found");
  const receipt = await rpc(ETH_RPC_PRIMARY, "eth_getTransactionReceipt", [txid]);
  const notes = [];
  let confidence = "high";
  const sources = [{ name: "ethereum.publicnode.com", method: "eth_getTransactionByHash" }];
  try {
    const other = await rpc(ETH_RPC_CORROBORATE, "eth_getTransactionByHash", [txid]);
    sources.push({ name: "cloudflare-eth.com", method: "eth_getTransactionByHash" });
    if (!other || other.hash !== tx.hash || other.blockHash !== tx.blockHash) {
      confidence = "medium";
      notes.push("Independent ETH RPC disagrees on transaction");
    } else {
      notes.push("Independent ETH RPC agrees on transaction");
    }
  } catch {
    confidence = "medium";
    notes.push("Corroborating ETH RPC unavailable");
  }
  const blockNumber = hexToInt(tx.blockNumber);
  let timestamp = null;
  if (tx.blockNumber) {
    const block = await rpc(ETH_RPC_PRIMARY, "eth_getBlockByNumber", [tx.blockNumber, false]);
    if (block) timestamp = iso(hexToInt(block.timestamp));
  }
  const latest = hexToInt(await rpc(ETH_RPC_PRIMARY, "eth_blockNumber", []));
  const confirmations = blockNumber ? latest - blockNumber + 1 : 0;
  const value = hexToBigInt(tx.value);
  const status = receipt ? receipt.status : null;
  const normalized = {
    txid: tx.hash,
    chain: "ethereum",
    from: (tx.from || "").toLowerCase(),
    to: (tx.to || "").toLowerCase() || null,
    value_wei: value.toString(),
    confirmed: Boolean(tx.blockNumber),
    confirmations,
    block_height: blockNumber || null,
    block_hash: tx.blockHash,
    timestamp,
    success: status == null ? null : status === "0x1",
    source: "ethereum.publicnode.com",
    relationship: "observed",
    confidence,
    ownership_inferred: false,
    transfers: [{
      from: (tx.from || "").toLowerCase(),
      to: (tx.to || "").toLowerCase() || null,
      wei: value.toString(),
      asset: "ETH",
      relationship: "observed",
    }],
  };
  return {
    query_type: "transaction",
    chain: "ethereum",
    transaction: normalized,
    sources,
    confidence,
    notes,
    observed_at: new Date().toISOString().replace(/\.\d{3}Z$/, "Z"),
    demo_data: false,
    ownership_inferred: false,
    finding: finding({
      source: "ethereum.publicnode.com",
      chain: "ethereum",
      timestamp,
      confirmation_status: confirmations ? `confirmed_${confirmations}_blocks` : "unconfirmed",
      confidence,
    }),
  };
}

async function lookup(kind, chain, identifier) {
  if (chain === "bitcoin" && kind === "address") return btcAddress(identifier);
  if (chain === "bitcoin" && kind === "transaction") return btcTransaction(identifier);
  if (chain === "ethereum" && kind === "address") return ethAddress(identifier);
  if (chain === "ethereum" && kind === "transaction") return ethTransaction(identifier);
  throw new ChainClientError("Unsupported chain or query type");
}

async function providerHealth() {
  const probes = [
    ["blockstream.info", `${BTC_PRIMARY}/blocks/tip/height`, null],
    ["mempool.space", `${BTC_CORROBORATE}/blocks/tip/height`, null],
    ["ethereum.publicnode.com", ETH_RPC_PRIMARY, { jsonrpc: "2.0", id: 1, method: "eth_blockNumber", params: [] }],
    ["cloudflare-eth.com", ETH_RPC_CORROBORATE, { jsonrpc: "2.0", id: 1, method: "eth_blockNumber", params: [] }],
  ];
  const checks = {};
  let ok = true;
  for (const [name, url, payload] of probes) {
    try {
      await httpJson(url, payload);
      checks[name] = "ok";
    } catch {
      checks[name] = "unavailable";
      ok = false;
    }
  }
  return { ok, providers: checks };
}

function node(address, chain, role = "counterparty") {
  return {
    id: address,
    label: address,
    chain,
    group: "Address",
    role,
    ownership_inferred: false,
    entity: null,
    risk_score: null,
  };
}

function edge(txid, src, dst, amount, asset, observed = true) {
  return {
    id: `${txid}:${src}:${dst}:${amount}`,
    tx_hash: txid,
    from: src,
    to: dst,
    amount,
    asset,
    relationship: observed ? "observed" : "inferred",
    confidence: observed ? "high" : "low",
    ownership_inferred: false,
  };
}

function detectBtcPeel(transactions, start) {
  const findings = [];
  for (const tx of transactions) {
    const outputs = (tx.outputs || []).filter((o) => o.address);
    if (outputs.length < 2) continue;
    const total = outputs.reduce((sum, o) => sum + Number(o.satoshis || 0), 0);
    if (total <= 0) continue;
    const dominant = outputs.reduce((best, o) => (Number(o.satoshis || 0) > Number(best.satoshis || 0) ? o : best));
    const share = Number(dominant.satoshis || 0) / total;
    const inputs = new Set((tx.inputs || []).map((i) => i.address));
    const outputAddrs = new Set(outputs.map((o) => o.address));
    if (!inputs.has(start) && !outputAddrs.has(start)) continue;
    if (share >= 0.8) {
      findings.push({
        tx_hash: tx.txid,
        pattern: "possible_peel_chain_hop",
        relationship: "inferred",
        confidence: "low",
        dominant_output: dominant.address,
        dominant_share: Number(share.toFixed(4)),
        smaller_outputs: outputs.filter((o) => o !== dominant).map((o) => o.address),
        source: tx.source,
        timestamp: tx.timestamp,
        confirmation_status: tx.confirmed ? "confirmed" : "unconfirmed",
        ownership_inferred: false,
        note: "Heuristic over observed outputs; not proof of peeling or ownership.",
      });
    }
  }
  return findings;
}

function detectEthPeel(transactions, start) {
  const outgoing = transactions.filter(
    (tx) => (tx.from || "").toLowerCase() === start.toLowerCase() && Number(tx.value_wei || 0) > 0,
  );
  if (outgoing.length >= 3) {
    return [{
      pattern: "repeated_outgoing_transfers",
      relationship: "inferred",
      confidence: "low",
      count: outgoing.length,
      ownership_inferred: false,
      note: "Repeated observed outgoing transfers; not a confirmed peel chain.",
    }];
  }
  return [];
}

function mixerAnalysis(start, mixerName) {
  return {
    status: "NOT_INDEPENDENTLY_VERIFIED",
    mixer: mixerName,
    source_address: start,
    correlations: [],
    relationship: "inferred",
    confidence: "none",
    ownership_inferred: false,
    notes: [
      "No independently verified mixer address labels are loaded.",
      "Mixer correlation is withheld until labels can be checked against a public source.",
      "Demo mixer fixtures are never returned as live evidence.",
    ],
    demo_data: false,
  };
}

async function buildTrace(startAddress, maxHops = 2) {
  const [kind, chain, normalized] = classifyQuery(startAddress);
  if (kind === "transaction") {
    const txPayload = await lookup("transaction", chain, normalized);
    const tx = txPayload.transaction;
    const nodes = {};
    const edges = [];
    if (chain === "bitcoin") {
      for (const inp of tx.inputs || []) if (inp.address) nodes[inp.address] = node(inp.address, chain, "input");
      for (const out of tx.outputs || []) if (out.address) nodes[out.address] = node(out.address, chain, "output");
      for (const transfer of tx.transfers || []) {
        edges.push(edge(tx.txid, transfer.from, transfer.to, String(transfer.satoshis), "BTC"));
      }
    } else {
      if (tx.from) nodes[tx.from] = node(tx.from, chain, "sender");
      if (tx.to) nodes[tx.to] = node(tx.to, chain, "recipient");
      if (tx.from && tx.to) edges.push(edge(tx.txid, tx.from, tx.to, tx.value_wei || "0", "ETH"));
    }
    return {
      trace_id: `TRACE-${normalized.slice(0, 12)}`,
      status: "COMPLETED",
      start_address: normalized,
      chain,
      query_type: "transaction",
      visualization_data: { nodes: Object.values(nodes), edges },
      summary: {
        conclusion: "Observed transaction graph from public chain data.",
        risk_level: "UNSCORED",
        total_value_usd: null,
        relationship: "observed",
        confidence: txPayload.confidence,
      },
      heuristics: { peel_chain: [], mixer: mixerAnalysis(normalized, "unspecified") },
      sources: txPayload.sources,
      notes: txPayload.notes,
      demo_data: false,
      ownership_inferred: false,
      observed_transaction: tx,
    };
  }

  const payload = await lookup("address", chain, normalized);
  const nodes = { [normalized]: node(normalized, chain, "start") };
  const edges = [];
  const seenTx = new Set();
  const hopAddresses = new Set([normalized]);

  const ingestBtc = (addrPayload) => {
    for (const tx of addrPayload.transactions || []) {
      if (!tx.txid || seenTx.has(tx.txid)) continue;
      seenTx.add(tx.txid);
      for (const transfer of tx.transfers || []) {
        if (!transfer.from || !transfer.to) continue;
        if (!nodes[transfer.from]) nodes[transfer.from] = node(transfer.from, chain);
        if (!nodes[transfer.to]) nodes[transfer.to] = node(transfer.to, chain);
        edges.push(edge(tx.txid, transfer.from, transfer.to, String(transfer.satoshis), "BTC"));
        hopAddresses.add(transfer.from);
        hopAddresses.add(transfer.to);
      }
    }
  };
  const ingestEth = (addrPayload) => {
    for (const tx of addrPayload.transactions || []) {
      if (!tx.txid || seenTx.has(tx.txid) || !tx.from || !tx.to) continue;
      seenTx.add(tx.txid);
      if (!nodes[tx.from]) nodes[tx.from] = node(tx.from, chain);
      if (!nodes[tx.to]) nodes[tx.to] = node(tx.to, chain);
      edges.push(edge(tx.txid, tx.from, tx.to, tx.value_wei || "0", "ETH"));
      hopAddresses.add(tx.from);
      hopAddresses.add(tx.to);
    }
  };

  let peel;
  if (chain === "bitcoin") {
    ingestBtc(payload);
    peel = detectBtcPeel(payload.transactions || [], normalized);
  } else {
    ingestEth(payload);
    peel = detectEthPeel(payload.transactions || [], normalized);
  }

  if (maxHops > 1) {
    const counterparties = [...hopAddresses].filter((a) => a !== normalized).slice(0, 3);
    for (const addr of counterparties) {
      try {
        const nxt = await lookup("address", chain, addr);
        if (chain === "bitcoin") ingestBtc(nxt);
        else ingestEth(nxt);
      } catch {
        continue;
      }
    }
  }

  const nodeList = Object.values(nodes);
  return {
    trace_id: `TRACE-${normalized.slice(0, 12)}`,
    status: "COMPLETED",
    start_address: normalized,
    chain,
    query_type: "address",
    visualization_data: { nodes: nodeList.slice(0, 80), edges: edges.slice(0, 120) },
    summary: {
      conclusion: "Observed public-chain fund-flow graph. Heuristic flags are inferred.",
      risk_level: "UNSCORED",
      total_value_usd: null,
      relationship: "observed",
      confidence: payload.confidence,
      node_count: Math.min(nodeList.length, 80),
      edge_count: Math.min(edges.length, 120),
    },
    address: payload,
    heuristics: { peel_chain: peel, mixer: mixerAnalysis(normalized, "unspecified") },
    sources: payload.sources,
    notes: payload.notes,
    demo_data: false,
    ownership_inferred: false,
    balance: payload.balance,
  };
}

async function getAddressIntelligence(addressHash) {
  const [kind, chain, normalized] = classifyQuery(addressHash);
  if (kind !== "address") throw new QueryRejected("Expected address");
  const payload = await lookup("address", chain, normalized);
  payload.attributed_entity = null;
  payload.risk_score = null;
  payload.is_high_risk = false;
  payload.intelligence_note = "No independently verified entity attribution is attached. An address is not proof of ownership.";
  return payload;
}

function nowIso() {
  return new Date().toISOString().replace(/\.\d{3}Z$/, "Z");
}

async function ensureSchema(env) {
  await env.DB.batch([
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS tenants (
      tenant_id TEXT PRIMARY KEY, token_hash TEXT NOT NULL, created_at TEXT NOT NULL, label TEXT)`),
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS watchlist (
      id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, chain TEXT NOT NULL, address TEXT NOT NULL, created_at TEXT NOT NULL,
      UNIQUE(tenant_id, chain, address), FOREIGN KEY(tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE)`),
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS investigations (
      id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, title TEXT NOT NULL, payload TEXT NOT NULL,
      created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
      FOREIGN KEY(tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE)`),
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS alerts (
      id TEXT PRIMARY KEY, tenant_id TEXT NOT NULL, chain TEXT NOT NULL, address TEXT NOT NULL,
      enabled INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL,
      FOREIGN KEY(tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE)`),
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS rate_limits (
      ip TEXT PRIMARY KEY, window_start INTEGER NOT NULL, count INTEGER NOT NULL)`),
    env.DB.prepare("CREATE TABLE IF NOT EXISTS verified_events(event_id TEXT PRIMARY KEY, nonce TEXT NOT NULL)"),
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS licenses (
      license_id TEXT PRIMARY KEY, license_hash TEXT NOT NULL UNIQUE, license_plain TEXT,
      checkout_session_id TEXT UNIQUE, subscription_id TEXT, offer_id TEXT NOT NULL,
      status TEXT NOT NULL, claimed INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL)`),
    env.DB.prepare(`CREATE TABLE IF NOT EXISTS creator_pay_quotes (
      quote_id TEXT PRIMARY KEY, offer_id TEXT NOT NULL, status TEXT NOT NULL,
      created_at TEXT NOT NULL, expires_at TEXT NOT NULL, authorization_id TEXT, consented_at TEXT)`),
  ]);
  try {
    await env.DB.prepare("ALTER TABLE tenants ADD COLUMN license_id TEXT").run();
  } catch {
    // Column already exists on upgraded databases.
  }
}

const TRACER_OFFERS = new Set([
  "cra_crypto_tracer_professional",
  "cra_crypto_tracer_professional_annual",
]);

function hexFromBytes(bytes) {
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function hmacSha256Hex(secret, message) {
  const key = await crypto.subtle.importKey(
    "raw",
    new TextEncoder().encode(secret),
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"],
  );
  const sig = await crypto.subtle.sign("HMAC", key, new TextEncoder().encode(message));
  return hexFromBytes(new Uint8Array(sig));
}

async function verifyStripeSignature(raw, header, secret) {
  if (!header || typeof secret !== "string" || !secret.trim()) return false;
  const parts = Object.fromEntries(
    header.split(",").map((item) => {
      const trimmed = item.trim();
      const idx = trimmed.indexOf("=");
      return idx === -1 ? [trimmed, ""] : [trimmed.slice(0, idx), trimmed.slice(idx + 1)];
    }),
  );
  const timestamp = Number(parts.t);
  if (!Number.isSafeInteger(timestamp) || !timestamp || Math.abs(Date.now() / 1000 - timestamp) > 300) return false;
  const expected = await hmacSha256Hex(secret, `${parts.t}.${raw}`);
  const candidates = header.split(",").filter((item) => item.startsWith("v1=")).map((item) => item.slice(3));
  return candidates.some((value) => value.length === expected.length && timingSafeEqual(value, expected));
}

async function redeemLicense(licenseKey, env) {
  const key = String(licenseKey || "").trim();
  if (!key) return null;
  const digest = await hashToken(key, env);
  const row = await env.DB.prepare("SELECT license_id, license_hash, status FROM licenses WHERE license_hash = ?").bind(digest).first();
  if (row && timingSafeEqual(digest, row.license_hash) && row.status === "active") return row.license_id;
  return null;
}

const OWN_ACCOUNT = "acct_1SWSFl91rcBNOGHh";

function blockedEvidence(value) {
  if (typeof value === "string") {
    return /^(settled|simulated|quarantined_false_success|unbacked_claim|pending|requires_capture|unknown)$/i.test(value.trim())
      || /CRA-968M-BEN-572|31\s*U\.?S\.?C\.?\s*§?\s*1304|\$\s*(?:968M|96\.8M|972\.5M|1\.71B|2\.17B|7\.1M|4\.5M|968000000|96800000|972500000|1710000000|2170000000|7100000|4500000)/i.test(value.replace(/,/g, ""));
  }
  return value && typeof value === "object" && Object.entries(value).some(([k,v]) =>
    (/^(simulated|simulation|is_test|mock|test|test_mode|test_clock)$/i.test(k) && v !== false && v !== null)
    || (/^(account|account_id|stripe_account|context|on_behalf_of)$/i.test(k) && v !== null && v !== OWN_ACCOUNT)
    || blockedEvidence(v));
}

// Staging validates receipts only. It cannot enter the production license path.
export async function verifyReceipt(raw, signature, env, staging = false) {
  if (!await verifyStripeSignature(raw, signature, env.STRIPE_WEBHOOK_SECRET)) return null;
  let event;
  try { event = JSON.parse(raw); } catch { return null; }
  const obj = event?.data?.object;
  const mode = staging ? "staging" : "production";
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) return null;
  if (env.QPS_MODE !== mode || env.STRIPE_ACCOUNT_ID !== OWN_ACCOUNT
      || typeof event?.id !== "string" || !/^evt_[A-Za-z0-9]+$/.test(event.id)
      || event.object !== "event" || !obj || blockedEvidence(event)
      || event.livemode !== !staging || obj.livemode !== !staging
      || [event, obj.metadata, event.metadata].some(v => v != null &&
        (typeof v !== "object" || Array.isArray(v) || ("mode" in v && v.mode !== mode)))
      || [event.metadata, obj.metadata].some(v => v && ("livemode" in v && String(v.livemode) !== String(!staging)))
      || (event.status !== undefined && event.status !== "succeeded")
      || (event.account !== undefined && event.account !== OWN_ACCOUNT)
      || (event.context !== undefined && event.context !== OWN_ACCOUNT)) return null;
  if (["checkout.session.completed","checkout.session.async_payment_succeeded"].includes(event.type)) {
    const offer = obj.metadata?.offer_id || obj.subscription_details?.metadata?.offer_id;
    if (obj.object !== "checkout.session" || obj.status !== "complete" || obj.payment_status !== "paid"
        || !["payment","subscription"].includes(obj.mode) || !TRACER_OFFERS.has(offer)
        || typeof obj.id !== "string" || !(staging ? /^cs_test_[a-zA-Z0-9]+$/ : /^cs_live_[a-zA-Z0-9]+$/).test(obj.id)
        || !Number.isSafeInteger(obj.amount_total) || obj.amount_total <= 0
        || !/^[a-z]{3}$/.test(obj.currency || "")) return null;
  } else if (!["customer.subscription.deleted","customer.subscription.updated"].includes(event.type)
      || obj.object !== "subscription" || !/^sub_[a-zA-Z0-9]+$/.test(obj.id || "")
      || !["active","canceled","incomplete_expired","unpaid"].includes(obj.status)) return null;
  return event;
}

// D1 batch is atomic. A retry cannot acquire the existing event's nonce.
async function recordOnce(env, eventId, statement, args) {
  const nonce = crypto.randomUUID();
  const results = await env.DB.batch([
    env.DB.prepare("INSERT INTO verified_events(event_id,nonce) VALUES (?,?) ON CONFLICT(event_id) DO NOTHING").bind(eventId,nonce),
    env.DB.prepare(statement).bind(...args,eventId,nonce),
  ]);
  if (results?.length !== 2 || results.some(r => r.success !== true)) throw new Error("Receipt write failed");
}

async function issuePaidLicense(env, session, eventId) {
  const offerId = String(session.metadata?.offer_id || session.subscription_details?.metadata?.offer_id || "");
  if (!TRACER_OFFERS.has(offerId)) return;
  if (session.payment_status !== "paid") throw new Error("Unpaid");
  const sessionId = session.id;
  const licenseId = crypto.randomUUID();
  const key = `qp_tracer_${newToken()}`;
  const subscriptionId = typeof session.subscription === "string" ? session.subscription : session.subscription?.id || null;
  await recordOnce(env, eventId,
    `INSERT INTO licenses(license_id, license_hash, license_plain, checkout_session_id, subscription_id, offer_id, status, claimed, created_at)
     SELECT ?, ?, ?, ?, ?, ?, 'active', 0, ? WHERE EXISTS
     (SELECT 1 FROM verified_events WHERE event_id=? AND nonce=?)
     ON CONFLICT(checkout_session_id) DO NOTHING`,
    [licenseId, await hashToken(key, env), key, sessionId, subscriptionId, offerId, nowIso()]);
}

async function checkRateLimit(request, env) {
  const limit = Number(env.RATE_LIMIT_PER_MINUTE || 60);
  const ip = clientIp(request);
  const now = Math.floor(Date.now() / 1000);
  const row = await env.DB.prepare("SELECT window_start, count FROM rate_limits WHERE ip = ?").bind(ip).first();
  if (!row || now - row.window_start >= 60) {
    await env.DB.prepare(
      "INSERT INTO rate_limits(ip, window_start, count) VALUES (?, ?, 1) ON CONFLICT(ip) DO UPDATE SET window_start=excluded.window_start, count=1",
    ).bind(ip, now).run();
    return null;
  }
  if (row.count >= limit) {
    return json({ error: "Rate limit exceeded", retry_after_seconds: 60 }, 429, { "Retry-After": "60" });
  }
  await env.DB.prepare("UPDATE rate_limits SET count = count + 1 WHERE ip = ?").bind(ip).run();
  return null;
}

async function resolveTenant(request, env) {
  const token = extractBearer(request);
  if (!token) return null;
  const digest = await hashToken(token, env);
  const row = await env.DB.prepare(
    `SELECT tenants.tenant_id, tenants.token_hash, licenses.status
     FROM tenants LEFT JOIN licenses ON licenses.license_id = tenants.license_id
     WHERE tenants.token_hash = ?`,
  ).bind(digest).first();
  if (row && timingSafeEqual(digest, row.token_hash) && row.status === "active") return row.tenant_id;
  return null;
}

async function requireTenant(request, env) {
  const tenantId = await resolveTenant(request, env);
  if (!tenantId) return [null, json({ error: "Authentication required" }, 401)];
  return [tenantId, null];
}

function privacyJson() {
  return {
    product: "QPS CRA Crypto Tracer",
    public_chain_only: true,
    custody: false,
    collects: [
      "Search queries for public addresses and transaction hashes",
      "Professional license key and tenant token for watchlists, saved investigations, alerts, and reports",
      "Stripe checkout session id used once to deliver a paid license",
      "Standard request logs with redacted identifiers",
    ],
    does_not_collect: ["Seed phrases", "Private keys", "Wallet signing material", "Payment card data"],
    account_deletion: "DELETE /api/v1/account with the tenant token",
    website_deletion: "https://tracer-api.quickprompt.solutions/delete-account",
    privacy_page: "https://tracer-api.quickprompt.solutions/privacy",
    contact: "info@quickprompt.solutions",
  };
}

function pageShell(title, body) {
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${title}</title>
<style>
body{font-family:Georgia,serif;background:#0b1020;color:#e8edf7;margin:0;padding:24px;line-height:1.5}
main{max-width:760px;margin:0 auto} a{color:#f4bc4f} input,button{font:inherit;padding:8px 10px;box-sizing:border-box;max-width:100%}
input{width:100%}
button{background:#f4bc4f;border:0;color:#1a1204;cursor:pointer} .card{background:#151b2e;padding:16px;border-radius:12px;overflow:hidden}
</style></head><body><main>${body}</main></body></html>`;
}

async function readJson(request) {
  try {
    return await request.json();
  } catch {
    return {};
  }
}

const CREATOR_PAY_RIGHTS = "QuickPrompt supplies software and intellectual property only. It does not hold funds or keys. A licensed processor or bank pays creators directly and collects the QuickPrompt fee separately. No subscription is sold. No fee is deducted unless it is shown before authorization. No regulatory approval is claimed.";
const CLEARED_MARKETS = new Set(["US","AT","BE","BG","HR","CY","CZ","DK","EE","FI","FR","DE","GR","HU","IE","IT","LV","LT","LU","MT","NL","PL","PT","RO","SK","SI","ES","SE","IS","LI","NO","GB","CA","AU","NZ","SG","JP","BR","IN"]);

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  }[ch]));
}

function publicCreatorOffer(offer) {
  return {
    offer_id: offer.offer_id,
    name: offer.name,
    amount_cents: offer.amount_cents,
    currency: offer.currency,
    display_price: offer.display_price,
    billing: offer.billing,
    billing_disclosure: offer.billing_disclosure,
    platform_fee_cents: 0,
    creator_royalty_cents: 0,
    tax_added: false,
    fee_disclosure: CREATOR_PAY_RIGHTS,
    attribution: CREATOR_PAY_RIGHTS,
    settlement_rail: "none",
    checkout: "disabled",
  };
}

function creatorPayCatalog() {
  return {
    engine: "creator_pay",
    seller: "QuickPrompt Solutions LLC",
    product: "QPS CRA Crypto Tracer",
    basic_tracing: {
      offer_id: "cra_crypto_tracer_basic",
      price: "$0.00",
      amount_cents: 0,
      consent_required: false,
      note: "Public Bitcoin and Ethereum lookup. No account and no payment.",
    },
    offers: [],
    subscriptions: false,
    rights_summary: CREATOR_PAY_RIGHTS,
    settlement_rail: "licensed_processor_or_bank_not_contracted",
    checkout: "disabled",
    revenue_recognition: "not_recognized_until_reconciled_settlement",
    creator_pay_ready: false,
    legal: {
      creator_pay_legal_ready: false,
      documents_located: 0,
      documents_expected: 18,
      primary_sources_located: 0,
      primary_sources_expected: 137,
      regulatory_approval_claimed: false,
      subscriptions: false,
      holds_funds: false,
      holds_keys: false,
    },
  };
}

function creatorPayBlocked(request) {
  const country = String(request.headers.get("CF-IPCountry") || request.headers.get("X-QPS-Country") || "").toUpperCase();
  if (!CLEARED_MARKETS.has(country)) {
    return json({ error: "Creator Pay is not offered in this market", creator_pay_legal_ready: false }, 451);
  }
  return json({
    error: "Creator Pay is not legally ready. No fee schedule, counsel review, or processor contract is evidenced.",
    creator_pay_legal_ready: false,
    subscriptions: false,
    checkout: "disabled",
  }, 403);
}

function wantsHtml(request) {
  const type = request.headers.get("content-type") || "";
  if (type.includes("application/x-www-form-urlencoded") || type.includes("multipart/form-data")) return true;
  const accept = request.headers.get("accept") || "";
  return accept.includes("text/html") && !accept.includes("application/json");
}

async function readBody(request) {
  const type = request.headers.get("content-type") || "";
  if (type.includes("application/json")) return readJson(request);
  if (type.includes("application/x-www-form-urlencoded") || type.includes("multipart/form-data")) {
    const form = await request.formData();
    const out = {};
    for (const [key, value] of form.entries()) out[key] = String(value);
    return out;
  }
  return readJson(request);
}

const DESK_CSS = `body{margin:0;background:#070b14;color:#f4efe4;font-family:Avenir Next,Segoe UI,sans-serif;line-height:1.5}a{color:#e4b44a;overflow-wrap:anywhere}main{max-width:1080px;margin:0 auto;padding:28px 20px 64px}.mast{display:flex;justify-content:space-between;gap:16px;border-bottom:1px solid #2a3650;padding-bottom:16px}.mark{font-family:Palatino,Georgia,serif;letter-spacing:.18em;font-size:.78rem;color:#e4b44a}.credit,.note,.lede{color:#b7c0d0}h1,h2,h3{font-family:Palatino,Georgia,serif;font-weight:500;overflow-wrap:anywhere}h1{font-size:clamp(2.2rem,5vw,4rem)}.desk{display:grid;gap:16px;margin-top:28px}@media(min-width:860px){.desk{grid-template-columns:1.15fr .85fr}}.card{background:#10182a;border:1px solid #2a3650;padding:18px}.kicker{color:#e4b44a;letter-spacing:.14em;font-size:.72rem;text-transform:uppercase}.price{font-family:Palatino,Georgia,serif;font-size:2rem}input{width:100%;font:inherit;padding:12px;background:#070b14;color:#f4efe4;border:1px solid #2a3650}button{font:inherit;background:#e4b44a;color:#1a1204;border:0;padding:10px 16px}.gates{list-style:none;padding:0}.gates li{display:flex;justify-content:space-between;border-top:1px solid #2a3650;padding:8px 0}.closed,.error{color:#ffb4a8}.seal{display:flex;flex-wrap:wrap;gap:8px}.seal span,.fact{border:1px solid #2a3650;padding:8px}.facts{display:grid;gap:10px}@media(min-width:700px){.facts{grid-template-columns:repeat(3,1fr)}}.trail-wrap{overflow-x:auto}.trail{width:100%;min-width:720px;border-collapse:collapse}.trail td,.trail th{border-top:1px solid #2a3650;padding:8px;text-align:left;word-break:break-all}.trail td.amount{white-space:nowrap;word-break:normal}pre{white-space:pre-wrap;word-break:break-word}`;

function deskShell(title, body) {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${escapeHtml(title)}</title><style>${DESK_CSS}</style></head><body><main>
<header class="mast"><div><div class="mark">QUICKPROMPT</div><p class="credit">CRA Protocol crypto tracer. Built and directed by Cory Michael Miller.</p></div>
<nav><a href="/">Trace desk</a> · <a href="/privacy">Privacy</a> · <a href="/delete-account">Delete account</a></nav></header>
${body}</main></body></html>`;
}

function rightsCard() {
  return `<section class="card"><p class="kicker">Earn</p><h2>Creator Pay</h2>
<p>This is the way a creation is bought, licensed, or rewarded. The price, your share, and the QuickPrompt fee appear before anyone pays.</p>
<p>${escapeHtml(CREATOR_PAY_RIGHTS)}</p>
<p>Creator Pay is not open yet. No receipt has been issued.</p></section>`;
}

function evidenceHtml(payload, origin = "") {
  const address = typeof payload.address === "string" ? payload.address : (payload.address && payload.address.hash) || payload.query || "";
  const balance = payload.balance || {};
  const balanceLabel = balance.btc != null ? `${balance.btc} BTC` : balance.eth != null ? `${balance.eth} ETH` : (balance.confirmed != null ? String(balance.confirmed) : "Not reported");
  const sources = Array.isArray(payload.sources) ? payload.sources.map((item) => item && item.name).filter(Boolean).join(", ") : "";
  const rows = [];
  for (const tx of (payload.transactions || []).slice(0, 8)) {
    const transfers = Array.isArray(tx.transfers) && tx.transfers.length ? tx.transfers.slice(0, 3) : [{ from: tx.from, to: tx.to, satoshis: null }];
    for (const transfer of transfers) {
      const amount = transfer.satoshis != null ? `${(Number(transfer.satoshis) / 1e8).toFixed(8)} BTC` : (tx.value_wei != null ? `${(Number(tx.value_wei) / 1e18).toFixed(8)} ETH` : "Observed");
      const link = (value) => value ? `<a href="/?q=${encodeURIComponent(value)}">${escapeHtml(value)}</a>` : "—";
      rows.push(`<tr><td>${link(transfer.from)}</td><td>${link(transfer.to)}</td><td class="amount">${escapeHtml(amount)}</td><td>${link(tx.txid)}</td></tr>`);
      if (rows.length >= 8) break;
    }
    if (rows.length >= 8) break;
  }
  const trail = rows.length
    ? `<div class="trail-wrap"><table class="trail"><thead><tr><th>From</th><th>To</th><th>Observed amount</th><th>Transaction</th></tr></thead><tbody>${rows.join("")}</tbody></table></div>`
    : `<p class="note">No recent transfers were returned for this query.</p>`;
  const sharePath = address ? `/?q=${encodeURIComponent(address)}` : "/";
  const share = origin ? `${origin.replace(/\/$/, "")}${sharePath}` : sharePath;
  return `<section class="card" id="evidence"><p class="kicker">Created</p><h2>${escapeHtml(address)}</h2>
<p class="kicker">Share</p><p><a href="${escapeHtml(share)}">${escapeHtml(share)}</a></p>
<div class="seal"><span>${payload.demo_data === false ? "LIVE PUBLIC CHAIN" : "UNCONFIRMED SOURCE"}</span><span>${payload.ownership_inferred === true ? "OWNERSHIP INFERRED" : "OWNERSHIP NOT INFERRED"}</span><span>${escapeHtml(payload.chain || "public chain")}</span></div>
<div class="facts"><div class="fact"><span class="note">Observed balance</span><b>${escapeHtml(balanceLabel)}</b></div><div class="fact"><span class="note">Sources</span><b>${escapeHtml(sources || "Public provider")}</b></div><div class="fact"><span class="note">Observed at</span><b>${escapeHtml(payload.observed_at || "This lookup")}</b></div></div>
<p>${escapeHtml(payload.intelligence_note || "An address is not proof of ownership.")}</p>
<h3>Observed trail</h3><p class="note">Each address opens a new trace. The trail records what the chain showed. It does not name a person.</p>${trail}
<details><summary>Full evidence record</summary><pre>${escapeHtml(JSON.stringify(payload, null, 2))}</pre></details></section>`;
}

function workspacePage({ query = "", resultHtml = "", error = "", quote = null, authorization = null } = {}) {
  const errorHtml = error ? `<p class="error" role="alert">${escapeHtml(error)}</p>` : "";
  const closed = (quote || authorization) ? `<p class="error" role="alert">Creator Pay legal review is not complete. Paid authorization stays closed.</p>` : "";
  return deskShell("QuickPrompt trace desk", `
<p class="kicker">QuickPrompt</p>
<h1>Create. Share. Earn.</h1>
<p class="lede">Create a public trace. Share the link. Earn when someone buys or licenses it. The account, the feed, and this trace stay free. No subscription is sold.</p>
${errorHtml}
<div class="desk"><section class="card"><p class="kicker">Create</p><h2>Public trace</h2><p class="price">Free</p>
<form method="get" action="/"><label>Public Bitcoin or Ethereum address or transaction<br>
<input name="q" value="${escapeHtml(query)}" autocomplete="off" spellcheck="false"></label>
<p><button type="submit">Create</button></p></form></section>
${rightsCard()}</div>
${resultHtml}${closed}`);
}

function quotePage({ error = "" } = {}) {
  const errorHtml = error ? `<p class="error" role="alert">${escapeHtml(error)}</p>` : "";
  return deskShell("Creator Pay", `${errorHtml}<h1>Creator Pay</h1>${rightsCard()}`);
}

function quotePayload(row) {
  return {
    quote_id: row.quote_id,
    status: "closed",
    expires_at: row.expires_at,
    checkout_url: null,
    checkout: "disabled",
    creator_pay_legal_ready: false,
    note: "Creator Pay legal review is not complete. Paid authorization stays closed.",
  };
}

function ledgerNeeded(path, method) {
  if (path.startsWith("/api/v1/creator-pay/quotes") || path === "/api/v1/creator-pay/authorize") return true;
  if (path === "/api/v1/stripe/webhook" || path === "/api/v1/licenses/claim" || path === "/api/v1/session") return true;
  if (path === "/api/v1/account" || path.startsWith("/api/v1/watchlist") || path.startsWith("/api/v1/investigations") || path.startsWith("/api/v1/alerts") || path === "/api/v1/reports") return true;
  if (path === "/delete-account" && method === "POST") return true;
  return false;
}

async function handle(request, env) {
  const url = new URL(request.url);
  const path = url.pathname.replace(/\/+$/, "") || "/";

  if (request.method === "OPTIONS") return new Response(null, { status: 204 });

  if (
    (path === "/api/v1/creator-pay/quotes" || path === "/api/v1/creator-pay/authorize") && request.method === "POST"
    || path.startsWith("/api/v1/creator-pay/quotes/") && request.method === "GET"
  ) {
    return creatorPayBlocked(request);
  }
  if (path.startsWith("/creator-pay/quotes/") && request.method === "GET") {
    return html(quotePage({ error: "Creator Pay legal review is not complete. Paid authorization stays closed." }), 403);
  }

  let ledgerReady = true;
  try {
    await ensureSchema(env);
    const limited = await checkRateLimit(request, env);
    if (limited) return limited;
  } catch (err) {
    ledgerReady = false;
    console.log(JSON.stringify({ error: "ledger_unavailable", name: err && err.name }));
  }
  if (!ledgerReady && (ledgerNeeded(path, request.method) || path.startsWith("/creator-pay/quotes/"))) {
    if (wantsHtml(request) || path === "/delete-account") {
      return html(workspacePage({ error: "The license ledger is unavailable. Free tracing still works." }), 503);
    }
    return json({ error: "License ledger unavailable", free_tracing: true }, 503);
  }

  console.log(JSON.stringify({ method: request.method, path: redact(path) }));

  if (path === "/healthz" && request.method === "GET") {
    const health = await providerHealth();
    if (!health.ok) return json({ status: "unhealthy", error: "ConnectionError", providers: health.providers, ledger: ledgerReady ? "ok" : "unavailable" }, 503);
    return json({
      status: ledgerReady ? "ok" : "degraded",
      mode: "live_public_chain",
      providers: health.providers,
      ledger: ledgerReady ? "ok" : "unavailable",
      free_tracing: true,
    }, ledgerReady ? 200 : 503);
  }

  if (path === "/" && request.method === "GET") {
    const query = String(url.searchParams.get("q") || "").trim();
    if (!query) return html(workspacePage());
    try {
      const [kind, chain, normalized] = classifyQuery(query);
      const payload = kind === "address" ? await getAddressIntelligence(normalized) : await lookup("transaction", chain, normalized);
      payload.classified_as = kind;
      payload.query = normalized;
      return html(workspacePage({
        query,
        resultHtml: evidenceHtml(payload, url.origin),
      }));
    } catch (err) {
      const message = err instanceof QueryRejected || err instanceof ChainClientError ? err.message : "Search failed";
      const status = err instanceof QueryRejected ? 400 : err instanceof ChainClientError ? 502 : 500;
      return html(workspacePage({ query, error: message }), status);
    }
  }

  if (path === "/api/v1/creator-pay/offers" && request.method === "GET") {
    return json(creatorPayCatalog());
  }

  if (path === "/api/v1/creator-pay/quotes" && request.method === "POST") {
    return creatorPayBlocked(request);
  }

  if ((path.startsWith("/creator-pay/quotes/") || path.startsWith("/api/v1/creator-pay/quotes/")) && request.method === "GET") {
    if (wantsHtml(request) || path.startsWith("/creator-pay/quotes/")) {
      return html(quotePage({ error: "Creator Pay legal review is not complete. Paid authorization stays closed." }), 403);
    }
    return creatorPayBlocked(request);
  }

  if (path === "/api/v1/creator-pay/authorize" && request.method === "POST") {
    return creatorPayBlocked(request);
  }

  if (path === "/favicon.ico" && request.method === "GET") {
    return new Response(null, { status: 204 });
  }

  if (path === "/privacy" && request.method === "GET") {
    return html(pageShell("QPS CRA Crypto Tracer privacy", `
      <h1>QPS CRA Crypto Tracer privacy</h1>
      <p>Effective 2026-12-25. Operator: QuickPrompt Solutions LLC. Contact: <a href="mailto:info@quickprompt.solutions">info@quickprompt.solutions</a>.</p>
      <div class="card">
        <p>This service analyzes public Bitcoin and Ethereum data only. It does not custody funds, collect seed phrases or private keys, or sign transactions.</p>
        <p>${escapeHtml(CREATOR_PAY_RIGHTS)}</p>
        <p>Creator Pay legal review is not complete. This page does not collect card data.</p>
        <p>Optional watchlists and saved investigations use a tenant token. You can delete that account in the app, on the <a href="/delete-account">account deletion page</a>, or by emailing support.</p>
        <p>Public-chain lookups contact independent providers. Those providers receive the queried public address or transaction hash.</p>
      </div>`));
  }

  if (path === "/delete-account" && request.method === "GET") {
    return html(pageShell("Delete tracer account", `
      <h1>Delete tracer account and local data</h1>
      <p>Paste the optional tenant token from the app to delete server-side watchlists, investigations, and alerts. Basic tracing does not create an account.</p>
      <form class="card" method="post" action="/delete-account">
        <label>Tenant token<br><input name="token" autocomplete="off" required style="width:100%;margin:8px 0"></label>
        <button type="submit">Delete account</button>
      </form>
      <p>You can also email <a href="mailto:info@quickprompt.solutions">info@quickprompt.solutions</a>.</p>`));
  }

  if (path === "/delete-account" && request.method === "POST") {
    const form = await request.formData();
    const token = String(form.get("token") || "").trim();
    if (!token) {
      return html(pageShell("Delete tracer account", "<h1>Deletion failed</h1><p>Enter the tenant token.</p><p><a href=\"/delete-account\">Try again</a></p>"), 400);
    }
    const digest = await hashToken(token, env);
    const row = await env.DB.prepare("SELECT tenant_id, token_hash FROM tenants WHERE token_hash = ?").bind(digest).first();
    if (!row || !timingSafeEqual(digest, row.token_hash)) {
      return html(pageShell("Delete tracer account", "<h1>Deletion failed</h1><p>Authentication required.</p><p><a href=\"/delete-account\">Try again</a></p>"), 401);
    }
    await env.DB.batch([
      env.DB.prepare("DELETE FROM watchlist WHERE tenant_id = ?").bind(row.tenant_id),
      env.DB.prepare("DELETE FROM investigations WHERE tenant_id = ?").bind(row.tenant_id),
      env.DB.prepare("DELETE FROM alerts WHERE tenant_id = ?").bind(row.tenant_id),
      env.DB.prepare("DELETE FROM tenants WHERE tenant_id = ?").bind(row.tenant_id),
    ]);
    return html(pageShell("Delete tracer account", "<h1>Account deleted</h1><p>Server-side watchlists, investigations, and alerts for this token were removed.</p>"));
  }

  if (path === "/api/v1/networks" && request.method === "GET") {
    return json({
      networks: [
        { id: "bitcoin", name: "Bitcoin", asset: "BTC", address_examples: ["1…", "3…", "bc1…"], sources: ["blockstream.info", "mempool.space"] },
        { id: "ethereum", name: "Ethereum", asset: "ETH", address_examples: ["0x…"], sources: ["ethereum.publicnode.com", "cloudflare-eth.com", "routescan.io", "ethplorer.io"] },
      ],
      custody: false,
      signing: false,
      demo_data: false,
    });
  }

  if (path.startsWith("/api/v1/address/") && request.method === "GET") {
    const addressHash = decodeURIComponent(path.slice("/api/v1/address/".length));
    try {
      sanitizeQuery(addressHash);
      return json(await getAddressIntelligence(addressHash));
    } catch (err) {
      if (err instanceof QueryRejected) return json({ error: err.message }, 400);
      if (err instanceof ChainClientError) return json({ error: "Public chain lookup failed", details: err.message }, 502);
      return json({ error: "Address lookup failed" }, 500);
    }
  }

  if (path.startsWith("/api/v1/tx/") && request.method === "GET") {
    const txHash = decodeURIComponent(path.slice("/api/v1/tx/".length));
    try {
      const [kind, chain, normalized] = classifyQuery(txHash);
      if (kind !== "transaction") return json({ error: "Expected a transaction hash" }, 400);
      return json(await lookup("transaction", chain, normalized));
    } catch (err) {
      if (err instanceof QueryRejected) return json({ error: err.message }, 400);
      if (err instanceof ChainClientError) {
        const status = String(err.message).toLowerCase().includes("not found") ? 404 : 502;
        return json({ error: "Public chain lookup failed", details: err.message }, status);
      }
      return json({ error: "Transaction lookup failed" }, 500);
    }
  }

  if (path === "/api/v1/search" && request.method === "GET") {
    try {
      const [kind, chain, normalized] = classifyQuery(url.searchParams.get("q") || "");
      const payload = kind === "address"
        ? await getAddressIntelligence(normalized)
        : await lookup("transaction", chain, normalized);
      payload.classified_as = kind;
      return json(payload);
    } catch (err) {
      if (err instanceof QueryRejected) return json({ error: err.message }, 400);
      if (err instanceof ChainClientError) return json({ error: "Public chain lookup failed", details: err.message }, 502);
      return json({ error: "Search failed" }, 500);
    }
  }

  if (path === "/api/v1/trace_graph" && request.method === "GET") {
    const start = url.searchParams.get("start_address");
    if (!start) return json({ error: "Missing 'start_address' parameter" }, 400);
    try {
      sanitizeQuery(start);
      const graph = await buildTrace(start);
      return json({
        trace_id: graph.trace_id,
        status: "COMPLETED",
        start_address: start,
        visualization_data: graph.visualization_data,
        summary: graph.summary,
        demo_data: false,
        ownership_inferred: false,
        chain: graph.chain,
        heuristics: graph.heuristics,
        sources: graph.sources,
        notes: graph.notes,
        balance: graph.balance,
        address: graph.address,
        observed_transaction: graph.observed_transaction,
      });
    } catch (err) {
      if (err instanceof QueryRejected) return json({ error: err.message }, 400);
      if (err instanceof ChainClientError) return json({ error: "Public chain lookup failed", details: err.message }, 502);
      return json({ error: "Tracing execution failed" }, 500);
    }
  }

  if (path === "/api/v1/analyze_mixer" && request.method === "GET") {
    const source = url.searchParams.get("source_address");
    const mixer = url.searchParams.get("mixer_name");
    if (!source || !mixer) return json({ error: "Missing 'source_address' or 'mixer_name' parameter" }, 400);
    try {
      sanitizeQuery(source);
      sanitizeQuery(mixer);
      return json(mixerAnalysis(source, mixer));
    } catch (err) {
      if (err instanceof QueryRejected) return json({ error: err.message }, 400);
      return json({ error: "Mixer analysis failed" }, 500);
    }
  }

  if (path === "/api/v1/stripe/webhook" && request.method === "POST") {
    const raw = await request.text();
    const event = await verifyReceipt(raw, request.headers.get("Stripe-Signature"), env);
    if (!event) return json({ error: "DENY" }, 400);
    const type = String(event.type || "");
    const obj = event.data?.object || {};
    if (type === "checkout.session.completed" || type === "checkout.session.async_payment_succeeded") {
      await issuePaidLicense(env, obj, event.id);
    } else if (type === "customer.subscription.deleted" || type === "customer.subscription.updated") {
      const status = String(obj.status || "");
      const subscriptionId = String(obj.id || "");
      if (subscriptionId && (type === "customer.subscription.deleted" || ["canceled", "unpaid", "incomplete_expired"].includes(status))) {
        await recordOnce(env, event.id, "UPDATE licenses SET status = 'inactive' WHERE subscription_id = ? AND EXISTS (SELECT 1 FROM verified_events WHERE event_id=? AND nonce=?)", [subscriptionId]);
      } else if (subscriptionId && status === "active") {
        await recordOnce(env, event.id, "UPDATE licenses SET status = 'active' WHERE subscription_id = ? AND EXISTS (SELECT 1 FROM verified_events WHERE event_id=? AND nonce=?)", [subscriptionId]);
      }
    }
    return json({ received: true });
  }

  if (path === "/api/v1/licenses/claim" && request.method === "POST") {
    const body = await readJson(request);
    const sessionId = String(body.session_id || "");
    if (!/^cs_(live|test)_[A-Za-z0-9]+$/.test(sessionId)) return json({ error: "A checkout session id is required" }, 400);
    const row = await env.DB.prepare(
      "SELECT license_id, license_plain, claimed, status FROM licenses WHERE checkout_session_id = ?",
    ).bind(sessionId).first();
    if (!row || row.status !== "active") return json({ status: "pending", error: "Payment confirmation is still pending" }, 409);
    if (row.claimed || !row.license_plain) return json({ error: "This license was already claimed. Use the key you saved." }, 409);
    await env.DB.prepare("UPDATE licenses SET claimed = 1, license_plain = NULL WHERE license_id = ?").bind(row.license_id).run();
    return json({
      status: "claimed",
      license_key: row.license_plain,
      note: "Save this license key. It is shown once. Basic tracing stays free without it.",
    });
  }

  if (path === "/api/v1/session" && request.method === "POST") {
    const body = await readJson(request);
    const licenseId = await redeemLicense(body.license_key, env);
    if (!licenseId) {
      return json({
        error: "A paid professional license is required for watchlists, saved cases, alerts, and reports",
        checkout: "https://quickprompt.solutions/tracer",
      }, 402);
    }
    const tenantId = crypto.randomUUID();
    const token = newToken();
    await env.DB.prepare("INSERT INTO tenants(tenant_id, token_hash, created_at, label, license_id) VALUES (?, ?, ?, ?, ?)")
      .bind(tenantId, await hashToken(token, env), nowIso(), String(body.label || "device").slice(0, 80), licenseId)
      .run();
    return json({
      tenant_id: tenantId,
      token,
      note: "Professional license accepted. Basic tracing needs no registration.",
    }, 201);
  }

  if (path === "/api/v1/account" && request.method === "DELETE") {
    const [tenantId, err] = await requireTenant(request, env);
    if (err) return err;
    await env.DB.batch([
      env.DB.prepare("DELETE FROM watchlist WHERE tenant_id = ?").bind(tenantId),
      env.DB.prepare("DELETE FROM investigations WHERE tenant_id = ?").bind(tenantId),
      env.DB.prepare("DELETE FROM alerts WHERE tenant_id = ?").bind(tenantId),
      env.DB.prepare("DELETE FROM tenants WHERE tenant_id = ?").bind(tenantId),
    ]);
    return json({ status: "deleted", tenant_id: tenantId });
  }

  if (path === "/api/v1/watchlist" && (request.method === "GET" || request.method === "POST")) {
    const [tenantId, err] = await requireTenant(request, env);
    if (err) return err;
    if (request.method === "GET") {
      const rows = await env.DB.prepare(
        "SELECT id, chain, address, created_at FROM watchlist WHERE tenant_id=? ORDER BY created_at DESC",
      ).bind(tenantId).all();
      return json({ items: rows.results || [] });
    }
    const body = await readJson(request);
    try {
      const [chain, address] = requireAddress(String(body.address || ""));
      const id = crypto.randomUUID();
      await env.DB.prepare(
        "INSERT OR IGNORE INTO watchlist(id, tenant_id, chain, address, created_at) VALUES (?,?,?,?,?)",
      ).bind(id, tenantId, chain, address, nowIso()).run();
      const row = await env.DB.prepare(
        "SELECT id, chain, address, created_at FROM watchlist WHERE tenant_id=? AND chain=? AND address=?",
      ).bind(tenantId, chain, address).first();
      return json(row, 201);
    } catch (e) {
      if (e instanceof QueryRejected) return json({ error: e.message }, 400);
      return json({ error: "Watchlist update failed" }, 500);
    }
  }

  if (path.startsWith("/api/v1/watchlist/") && request.method === "DELETE") {
    const [tenantId, err] = await requireTenant(request, env);
    if (err) return err;
    const itemId = decodeURIComponent(path.slice("/api/v1/watchlist/".length));
    const result = await env.DB.prepare("DELETE FROM watchlist WHERE tenant_id=? AND id=?").bind(tenantId, itemId).run();
    if (!result.meta.changes) return json({ error: "Watchlist item not found" }, 404);
    return json({ status: "deleted" });
  }

  if (path === "/api/v1/investigations" && (request.method === "GET" || request.method === "POST")) {
    const [tenantId, err] = await requireTenant(request, env);
    if (err) return err;
    if (request.method === "GET") {
      const rows = await env.DB.prepare(
        "SELECT id, title, created_at, updated_at FROM investigations WHERE tenant_id=? ORDER BY updated_at DESC",
      ).bind(tenantId).all();
      return json({ items: rows.results || [] });
    }
    const body = await readJson(request);
    const title = String(body.title || "Untitled investigation").slice(0, 120);
    if (body.payload != null && typeof body.payload !== "object") return json({ error: "payload must be an object" }, 400);
    const id = crypto.randomUUID();
    const stamp = nowIso();
    await env.DB.prepare(
      "INSERT INTO investigations(id, tenant_id, title, payload, created_at, updated_at) VALUES (?,?,?,?,?,?)",
    ).bind(id, tenantId, title, JSON.stringify(body.payload || {}), stamp, stamp).run();
    return json({ id, title, payload: body.payload || {}, created_at: stamp, updated_at: stamp }, 201);
  }

  if (path.startsWith("/api/v1/investigations/") && (request.method === "GET" || request.method === "DELETE")) {
    const [tenantId, err] = await requireTenant(request, env);
    if (err) return err;
    const investigationId = decodeURIComponent(path.slice("/api/v1/investigations/".length));
    if (request.method === "DELETE") {
      const result = await env.DB.prepare("DELETE FROM investigations WHERE tenant_id=? AND id=?").bind(tenantId, investigationId).run();
      if (!result.meta.changes) return json({ error: "Investigation not found" }, 404);
      return json({ status: "deleted" });
    }
    const row = await env.DB.prepare(
      "SELECT id, title, payload, created_at, updated_at FROM investigations WHERE tenant_id=? AND id=?",
    ).bind(tenantId, investigationId).first();
    if (!row) return json({ error: "Investigation not found" }, 404);
    return json({ ...row, payload: JSON.parse(row.payload) });
  }

  if (path === "/api/v1/alerts" && (request.method === "GET" || request.method === "POST")) {
    const [tenantId, err] = await requireTenant(request, env);
    if (err) return err;
    if (request.method === "GET") {
      const rows = await env.DB.prepare(
        "SELECT id, chain, address, enabled, created_at FROM alerts WHERE tenant_id=? ORDER BY created_at DESC",
      ).bind(tenantId).all();
      return json({
        items: rows.results || [],
        delivery: "in_app_only",
        note: "Push delivery is not enabled until a production notification service is authorized.",
      });
    }
    const body = await readJson(request);
    try {
      const [chain, address] = requireAddress(String(body.address || ""));
      const id = crypto.randomUUID();
      await env.DB.prepare(
        "INSERT INTO alerts(id, tenant_id, chain, address, enabled, created_at) VALUES (?,?,?,?,1,?)",
      ).bind(id, tenantId, chain, address, nowIso()).run();
      return json({ id, chain, address, enabled: true }, 201);
    } catch (e) {
      if (e instanceof QueryRejected) return json({ error: e.message }, 400);
      return json({ error: "Alert update failed" }, 500);
    }
  }

  if (path === "/api/v1/reports" && request.method === "POST") {
    const [, reportErr] = await requireTenant(request, env);
    if (reportErr) return reportErr;
    const body = await readJson(request);
    try {
      const [kind, chain, normalized] = classifyQuery(String(body.query || ""));
      const evidence = kind === "address" ? await buildTrace(normalized) : await lookup("transaction", chain, normalized);
      return json({
        title: `QPS CRA forensic report: ${normalized}`,
        generated_at: evidence.observed_at || evidence.address?.observed_at,
        query: normalized,
        chain,
        query_type: kind,
        disclaimer: "Observed public-chain data only. Heuristic flags are inferred. This report does not identify a natural person or prove ownership. Demo fixtures are excluded.",
        evidence,
        demo_data: false,
        ownership_inferred: false,
      });
    } catch (err) {
      if (err instanceof QueryRejected) return json({ error: err.message }, 400);
      if (err instanceof ChainClientError) return json({ error: "Public chain lookup failed", details: err.message }, 502);
      return json({ error: "Report failed" }, 500);
    }
  }

  if (path === "/api/v1/privacy" && request.method === "GET") return json(privacyJson());

  if (path === "/api/v1/commercial" && request.method === "GET") {
    return json({
      basic_tracing: "free_without_registration",
      professional_investigations: "paid_web_license",
      professional_checkout: "https://quickprompt.solutions/tracer",
      creator_pay: "/api/v1/creator-pay/offers",
      enterprise_api: "existing_qps_governed_api_and_quotes",
      mobile_billing: "The mobile app accepts a license key purchased on the website. It does not embed Stripe checkout. Apple In-App Purchase and Google Play Billing stay off until store products exist.",
      qps_web_plans: "https://quickprompt.solutions/tracer",
      iap_enabled: false,
      note: "Website checkout issues a professional license. Store billing stays off.",
    });
  }

  return json({ error: "not found" }, 404);
}

export default {
  async fetch(request, env) {
    try {
      const resp = await handle(request, env);
      return applySecurityHeaders(resp, request, env);
    } catch (err) {
      console.log(JSON.stringify({ error: "unhandled", name: err && err.name }));
      return applySecurityHeaders(json({ error: "Internal error" }, 500), request, env);
    }
  },
};
