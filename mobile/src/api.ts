const DEFAULT_BASE = "http://127.0.0.1:5000";

export function apiBase(): string {
  return (process.env.EXPO_PUBLIC_API_BASE || DEFAULT_BASE).replace(/\/$/, "");
}

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, init: RequestInit = {}, token?: string | null): Promise<T> {
  const headers: Record<string, string> = {
    Accept: "application/json",
    ...(init.body ? { "Content-Type": "application/json" } : {}),
  };
  if (token) headers.Authorization = `Bearer ${token}`;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 25000);
  try {
    const res = await fetch(`${apiBase()}${path}`, { ...init, headers, signal: controller.signal });
    const text = await res.text();
    const data = text ? JSON.parse(text) : {};
    if (!res.ok) {
      throw new ApiError(data.error || `Request failed (${res.status})`, res.status);
    }
    return data as T;
  } catch (err) {
    if (err instanceof ApiError) throw err;
    throw new ApiError("Network unavailable. Showing cached evidence only.", 0);
  } finally {
    clearTimeout(timer);
  }
}

export const api = {
  health: () => request<{ status: string }>("/healthz"),
  networks: () => request<{ networks: Array<{ id: string; name: string; asset: string }> }>("/api/v1/networks"),
  search: (q: string) => request<any>(`/api/v1/search?q=${encodeURIComponent(q)}`),
  trace: (q: string) => request<any>(`/api/v1/trace_graph?start_address=${encodeURIComponent(q)}`),
  mixer: (address: string, mixer: string) =>
    request<any>(`/api/v1/analyze_mixer?source_address=${encodeURIComponent(address)}&mixer_name=${encodeURIComponent(mixer)}`),
  report: (query: string, token: string) =>
    request<any>("/api/v1/reports", { method: "POST", body: JSON.stringify({ query }) }, token),
  privacy: () => request<any>("/api/v1/privacy"),
  commercial: () => request<any>("/api/v1/commercial"),
  createSession: (licenseKey: string) =>
    request<{ tenant_id: string; token: string }>("/api/v1/session", {
      method: "POST",
      body: JSON.stringify({ label: "mobile", license_key: licenseKey }),
    }),
  deleteAccount: (token: string) => request<any>("/api/v1/account", { method: "DELETE" }, token),
  watchlist: (token: string) => request<{ items: any[] }>("/api/v1/watchlist", {}, token),
  addWatch: (token: string, address: string) =>
    request<any>("/api/v1/watchlist", { method: "POST", body: JSON.stringify({ address }) }, token),
  deleteWatch: (token: string, id: string) => request<any>(`/api/v1/watchlist/${id}`, { method: "DELETE" }, token),
  investigations: (token: string) => request<{ items: any[] }>("/api/v1/investigations", {}, token),
  saveInvestigation: (token: string, title: string, payload: unknown) =>
    request<any>("/api/v1/investigations", { method: "POST", body: JSON.stringify({ title, payload }) }, token),
  alerts: (token: string) => request<{ items: any[]; note?: string }>("/api/v1/alerts", {}, token),
  addAlert: (token: string, address: string) =>
    request<any>("/api/v1/alerts", { method: "POST", body: JSON.stringify({ address }) }, token),
};
