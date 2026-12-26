import React, { useEffect, useMemo, useRef, useState } from "react";
import {
  ActivityIndicator,
  Pressable,
  SafeAreaView,
  ScrollView,
  Share,
  StyleSheet,
  Text,
  TextInput,
  View,
} from "react-native";
import { StatusBar } from "expo-status-bar";
import NetInfo from "@react-native-community/netinfo";
import { api, ApiError } from "./src/api";
import { GraphView } from "./src/GraphView";
import { QrScanner } from "./src/QrScanner";
import { storage } from "./src/storage";
import { palettes, ThemeMode } from "./src/theme";
import { SearchResult, TraceResult } from "./src/types";

type Tab = "trace" | "watch" | "cases" | "settings";

function short(value?: string | null) {
  if (!value) return "—";
  return value.length > 22 ? `${value.slice(0, 12)}…${value.slice(-8)}` : value;
}

export default function App() {
  const [mode, setMode] = useState<ThemeMode>("dark");
  const colors = palettes[mode];
  const [tab, setTab] = useState<Tab>("trace");
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  const [scan, setScan] = useState(false);
  const [result, setResult] = useState<SearchResult | null>(null);
  const [trace, setTrace] = useState<TraceResult | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [licenseKey, setLicenseKey] = useState("");
  const tokenRef = useRef<string | null>(null);
  const sessionPromise = useRef<Promise<string> | null>(null);
  const [watch, setWatch] = useState<any[]>([]);
  const [cases, setCases] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [networks, setNetworks] = useState<string>("Bitcoin, Ethereum");

  const styles = useMemo(() => makeStyles(colors, mode), [colors, mode]);

  useEffect(() => {
    (async () => {
      const savedTheme = await storage.getTheme();
      if (savedTheme) setMode(savedTheme);
      const savedToken = await storage.getToken();
      if (savedToken) {
        tokenRef.current = savedToken;
        setToken(savedToken);
      }
      const cache = await storage.getCache<{ result?: SearchResult; trace?: TraceResult }>();
      if (cache?.result) setResult(cache.result);
      if (cache?.trace) setTrace(cache.trace);
      try {
        const net = await api.networks();
        setNetworks(net.networks.map((n) => n.name).join(", "));
      } catch {
        setOffline(true);
      }
    })();
    const sub = NetInfo.addEventListener((state) => setOffline(!(state.isConnected && state.isInternetReachable !== false)));
    return () => sub();
  }, []);

  async function ensureSession() {
    if (tokenRef.current) return tokenRef.current;
    if (sessionPromise.current) return sessionPromise.current;
    const key = licenseKey.trim();
    if (!key) {
      throw new ApiError("Enter the professional license key from https://quickprompt.solutions/tracer", 402);
    }
    sessionPromise.current = (async () => {
      const created = await api.createSession(key);
      await storage.setToken(created.token);
      tokenRef.current = created.token;
      setToken(created.token);
      return created.token;
    })();
    try {
      return await sessionPromise.current;
    } finally {
      sessionPromise.current = null;
    }
  }

  async function runSearch(raw?: string) {
    const q = (raw ?? query).trim();
    if (!q) {
      setError("Enter a public wallet address or transaction hash.");
      return;
    }
    setBusy(true);
    setError(null);
    setScan(false);
    try {
      const found = await api.search(q);
      const graph = await api.trace(q);
      if (found.demo_data || graph.demo_data) {
        throw new ApiError("Refusing to display demo data as live evidence.", 500);
      }
      setResult(found);
      setTrace(graph);
      await storage.setCache({ result: found, trace: graph, query: q, cached_at: new Date().toISOString() });
    } catch (err) {
      const status = err instanceof ApiError ? err.status : 0;
      const message = err instanceof Error ? err.message : "Lookup failed";
      if (status >= 400 && status < 500) {
        setResult(null);
        setTrace(null);
        setError(message);
        return;
      }
      const cache = await storage.getCache<{ result?: SearchResult; trace?: TraceResult; query?: string }>();
      if (cache?.result && cache.query === q) {
        setResult(cache.result);
        setTrace(cache.trace || null);
        setError("Live lookup failed. Showing last cached observed result for this same query.");
      } else {
        setResult(null);
        setTrace(null);
        setError(message);
      }
    } finally {
      setBusy(false);
    }
  }

  async function refreshPrivate() {
    const t = tokenRef.current;
    if (!t) return;
    try {
      const [w, c, a] = await Promise.all([api.watchlist(t), api.investigations(t), api.alerts(t)]);
      setWatch(w.items);
      setCases(c.items);
      setAlerts(a.items);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load saved data");
    }
  }

  useEffect(() => {
    if ((tab === "watch" || tab === "cases") && token) refreshPrivate();
  }, [tab, token]);

  async function exportReport() {
    if (!query && !result?.address) return;
    try {
      const t = await ensureSession();
      const report = await api.report(query || String(result?.address), t);
      await Share.share({ message: JSON.stringify(report, null, 2), title: report.title });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Report failed");
    }
  }

  const balance = (result?.balance || trace?.balance) as Record<string, unknown> | undefined;
  const balanceText = balance
    ? balance.asset === "BTC"
      ? `${balance.btc} BTC (${balance.satoshis} satoshis)`
      : balance.asset === "ETH"
        ? `${balance.eth} ETH (${balance.wei} wei)`
        : JSON.stringify(balance)
    : null;

  return (
    <SafeAreaView style={styles.safe}>
      <StatusBar style={mode === "dark" ? "light" : "dark"} />
      <View style={styles.header}>
        <Text style={styles.brand} accessibilityRole="header">QPS CRA Tracer</Text>
        <Text style={styles.sub}>Public-chain analysis · no custody · no signing</Text>
      </View>
      {offline ? <Text style={styles.banner}>Offline or API unreachable. Cached evidence only.</Text> : null}
      <ScrollView contentContainerStyle={styles.body} keyboardShouldPersistTaps="handled">
        {tab === "trace" && (
          <View>
            <Text style={styles.label}>Supported networks: {networks}</Text>
            <TextInput
              value={query}
              onChangeText={setQuery}
              placeholder="Address or transaction hash"
              placeholderTextColor={colors.muted}
              autoCapitalize="none"
              autoCorrect={false}
              style={styles.input}
              accessibilityLabel="Public wallet address or transaction hash"
            />
            <View style={styles.row}>
              <Pressable style={styles.primary} onPress={() => runSearch()} accessibilityRole="button">
                <Text style={styles.primaryText}>Trace</Text>
              </Pressable>
              <Pressable style={styles.secondary} onPress={() => setScan((v) => !v)} accessibilityRole="button">
                <Text style={styles.secondaryText}>{scan ? "Hide QR" : "Scan QR"}</Text>
              </Pressable>
            </View>
            {scan ? (
              <QrScanner
                colors={colors}
                onClose={() => setScan(false)}
                onScan={(value) => {
                  setQuery(value);
                  runSearch(value);
                }}
              />
            ) : null}
            {busy ? <ActivityIndicator color={colors.accent} style={{ marginTop: 16 }} /> : null}
            {error && tab === "trace" ? <Text style={styles.error}>{error}</Text> : null}
            {result ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Observed finding</Text>
                <Text style={styles.meta}>Chain: {result.chain || trace?.chain}</Text>
                <Text style={styles.meta}>Source: {(result.sources || []).map((s) => s.name).join(", ") || "public chain"}</Text>
                <Text style={styles.meta}>Confidence: {result.confidence || result.finding?.confidence || "unspecified"}</Text>
                <Text style={styles.meta}>Relationship: observed public data</Text>
                <Text style={styles.meta}>Ownership inferred: no</Text>
                <Text style={styles.meta}>Demo data: {String(Boolean(result.demo_data))}</Text>
                {balanceText ? <Text style={styles.balance}>{balanceText}</Text> : null}
                {result.intelligence_note ? <Text style={styles.note}>{result.intelligence_note}</Text> : null}
                {(result.notes || []).map((note) => (
                  <Text key={note} style={styles.note}>{note}</Text>
                ))}
              </View>
            ) : null}
            {trace ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Fund-flow graph</Text>
                <Text style={styles.note}>Solid edges are observed transfers. Heuristic flags below are inferred.</Text>
                <GraphView
                  nodes={trace.visualization_data.nodes}
                  edges={trace.visualization_data.edges}
                  colors={colors}
                  start={trace.start_address}
                />
                <Text style={styles.meta}>Nodes: {trace.visualization_data.nodes.length} · Edges: {trace.visualization_data.edges.length}</Text>
                <Text style={styles.meta}>Risk: {String(trace.summary?.risk_level || "UNSCORED")}</Text>
                {(trace.heuristics?.peel_chain || []).length > 0 ? (
                  <Text style={styles.inferred}>
                    {(trace.heuristics?.peel_chain || []).length} inferred peel-chain candidate(s). These are heuristics over observed outputs, not proof of peeling or ownership.
                  </Text>
                ) : null}
                {(trace.heuristics?.peel_chain || []).slice(0, 3).map((item, idx) => (
                  <Text key={`${String(item.tx_hash || item.pattern)}-${idx}`} style={styles.inferred}>
                    Candidate {idx + 1}: {String(item.tx_hash || item.pattern)} · confidence {String(item.confidence)}
                  </Text>
                ))}
                <Text style={styles.inferred}>
                  Mixer: {String(trace.heuristics?.mixer?.status || "NOT_INDEPENDENTLY_VERIFIED")}
                </Text>
                <Pressable style={styles.secondary} onPress={exportReport}>
                  <Text style={styles.secondaryText}>Export forensic report</Text>
                </Pressable>
                <Pressable
                  style={styles.secondary}
                  onPress={async () => {
                    const t = await ensureSession();
                    await api.saveInvestigation(t, `Trace ${short(trace.start_address)}`, { result, trace });
                    setError(null);
                  }}
                >
                  <Text style={styles.secondaryText}>Save investigation</Text>
                </Pressable>
              </View>
            ) : null}
            {result?.transactions ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Evidence timeline</Text>
                {result.transactions.slice(0, 12).map((tx, idx) => (
                  <View key={String(tx.txid || idx)} style={styles.tx}>
                    <Text style={styles.meta}>{short(String(tx.txid || ""))}</Text>
                    <Text style={styles.note}>
                      {String(tx.timestamp || "unconfirmed")} · {tx.confirmed ? "confirmed" : "unconfirmed"} · {String(tx.source || "")}
                    </Text>
                  </View>
                ))}
              </View>
            ) : null}
            {result?.transaction ? (
              <View style={styles.card}>
                <Text style={styles.cardTitle}>Transaction</Text>
                <Text style={styles.meta}>{JSON.stringify(result.transaction, null, 2)}</Text>
              </View>
            ) : null}
          </View>
        )}

        {tab === "watch" && (
          <View>
            <Text style={styles.cardTitle}>Watchlist and optional alerts</Text>
            {error ? <Text style={styles.error}>{error}</Text> : null}
            {watch.length > 0 ? <Text style={styles.note}>{watch.length} saved watch item(s)</Text> : null}
            <Text style={styles.note}>Basic tracing stays free. Watchlists, saved cases, alerts, and reports need a professional license purchased at https://quickprompt.solutions/tracer. This app does not open Stripe checkout.</Text>
            {!token ? (
              <View>
                <TextInput
                  value={licenseKey}
                  onChangeText={setLicenseKey}
                  placeholder="Professional license key"
                  placeholderTextColor={colors.muted}
                  autoCapitalize="none"
                  autoCorrect={false}
                  style={styles.input}
                  accessibilityLabel="Professional license key"
                />
                <Pressable style={styles.secondary} onPress={() => ensureSession().then(() => refreshPrivate()).catch((err) => setError(err instanceof Error ? err.message : "License rejected"))}>
                  <Text style={styles.secondaryText}>Activate professional license</Text>
                </Pressable>
              </View>
            ) : null}
            <Pressable
              style={styles.primary}
              onPress={async () => {
                if (!query.trim()) {
                  setError("Trace an address first, then add it to the watchlist.");
                  return;
                }
                const t = await ensureSession();
                await api.addWatch(t, query.trim());
                await api.addAlert(t, query.trim());
                await refreshPrivate();
              }}
            >
              <Text style={styles.primaryText}>Watch current query</Text>
            </Pressable>
            {watch.map((item) => (
              <View key={item.id} style={styles.card}>
                <Text style={styles.meta}>{item.chain} · {item.address}</Text>
                <Pressable onPress={async () => { if (token) { await api.deleteWatch(token, item.id); await refreshPrivate(); } }}>
                  <Text style={styles.error}>Remove</Text>
                </Pressable>
              </View>
            ))}
            {alerts.map((item) => (
              <Text key={item.id} style={styles.note}>Alert armed for {short(item.address)} · in-app only</Text>
            ))}
          </View>
        )}

        {tab === "cases" && (
          <View>
            <Text style={styles.cardTitle}>Saved investigations</Text>
            {cases.length === 0 ? <Text style={styles.note}>No saved investigations yet.</Text> : null}
            {cases.map((item) => (
              <View key={item.id} style={styles.card}>
                <Text style={styles.meta}>{item.title}</Text>
                <Text style={styles.note}>{item.updated_at}</Text>
              </View>
            ))}
          </View>
        )}

        {tab === "settings" && (
          <View>
            <Text style={styles.cardTitle}>Settings, privacy, deletion</Text>
            <Pressable
              style={styles.secondary}
              onPress={async () => {
                const next = mode === "dark" ? "light" : "dark";
                setMode(next);
                await storage.setTheme(next);
              }}
            >
              <Text style={styles.secondaryText}>Switch to {mode === "dark" ? "light" : "dark"} mode</Text>
            </Pressable>
            <Text style={styles.note}>
              This app analyzes public blockchain data only. It never asks for seed phrases or private keys, never signs transactions, and never presents demo fixtures as live evidence.
            </Text>
            <Text style={styles.note}>Privacy policy: https://quickprompt.solutions/privacy</Text>
            <Text style={styles.note}>Account deletion is available in-app and on the website.</Text>
            <Text style={styles.note}>
              Professional features use a license key from https://quickprompt.solutions/tracer. This app does not embed Stripe checkout. Apple In-App Purchase and Google Play Billing stay off until store products exist.
            </Text>
            <Pressable
              style={styles.secondary}
              onPress={async () => {
                await storage.clearCache();
                setResult(null);
                setTrace(null);
              }}
            >
              <Text style={styles.secondaryText}>Clear cached evidence</Text>
            </Pressable>
            <Pressable
              style={styles.danger}
              onPress={async () => {
                if (token) {
                  try { await api.deleteAccount(token); } catch { /* still wipe local secrets */ }
                }
                await storage.clearToken();
                await storage.clearCache();
                tokenRef.current = null;
                setToken(null);
                setWatch([]);
                setCases([]);
                setAlerts([]);
                setError(null);
                setNotice("Account and local data deleted.");
              }}
            >
              <Text style={styles.dangerText}>Delete account and local data</Text>
            </Pressable>
            {notice ? <Text style={styles.note}>{notice}</Text> : null}
          </View>
        )}
      </ScrollView>
      <View style={styles.tabs}>
        {(["trace", "watch", "cases", "settings"] as Tab[]).map((item) => (
          <Pressable key={item} onPress={() => { setTab(item); setError(null); setNotice(null); }} style={styles.tab} accessibilityRole="tab">
            <Text style={[styles.tabText, tab === item ? { color: colors.accent } : null]}>{item}</Text>
          </Pressable>
        ))}
      </View>
    </SafeAreaView>
  );
}

function makeStyles(colors: (typeof palettes)[ThemeMode], mode: ThemeMode) {
  return StyleSheet.create({
    safe: { flex: 1, backgroundColor: colors.bg },
    header: { paddingHorizontal: 20, paddingTop: 12, paddingBottom: 8 },
    brand: { color: colors.text, fontSize: 24, fontWeight: "700" },
    sub: { color: colors.muted, marginTop: 4 },
    banner: { backgroundColor: colors.danger, color: "#fff", padding: 8, textAlign: "center" },
    body: { padding: 20, paddingBottom: 40 },
    label: { color: colors.muted, marginBottom: 8 },
    input: {
      borderWidth: 1,
      borderColor: colors.border,
      backgroundColor: colors.card,
      color: colors.text,
      borderRadius: 12,
      padding: 14,
      fontSize: 16,
    },
    row: { flexDirection: "row", gap: 12, marginTop: 12 },
    primary: { backgroundColor: colors.accent, padding: 14, borderRadius: 12, alignItems: "center", marginTop: 12, flex: 1 },
    primaryText: { color: mode === "dark" ? "#111" : "#fff", fontWeight: "700" },
    danger: { backgroundColor: colors.danger, padding: 14, borderRadius: 12, alignItems: "center", marginTop: 12 },
    dangerText: { color: "#fff", fontWeight: "700" },
    secondary: { borderWidth: 1, borderColor: colors.border, padding: 14, borderRadius: 12, alignItems: "center", marginTop: 12, flex: 1 },
    secondaryText: { color: colors.text, fontWeight: "600" },
    card: { backgroundColor: colors.card, borderRadius: 16, padding: 16, marginTop: 16, borderWidth: 1, borderColor: colors.border },
    cardTitle: { color: colors.text, fontSize: 18, fontWeight: "700", marginBottom: 8 },
    meta: { color: colors.text, marginBottom: 4 },
    note: { color: colors.muted, marginTop: 6 },
    inferred: { color: colors.inferred, marginTop: 6 },
    error: { color: colors.danger, marginTop: 12 },
    balance: { color: colors.good, marginTop: 8, fontFamily: "monospace" },
    tx: { borderTopWidth: 1, borderTopColor: colors.border, paddingVertical: 8 },
    tabs: { flexDirection: "row", borderTopWidth: 1, borderTopColor: colors.border, backgroundColor: colors.card },
    tab: { flex: 1, paddingVertical: 14, alignItems: "center" },
    tabText: { color: colors.muted, textTransform: "capitalize", fontWeight: "600" },
  });
}
