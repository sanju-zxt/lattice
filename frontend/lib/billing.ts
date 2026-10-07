import api from "./api";

/**
 * Thin typed client for the billing API (backend/routers/billing.py).
 * One place maps routes to types so the pricing and billing pages can't drift
 * from what the API actually returns.
 */

export interface Plan {
  id: string;
  name: string;
  price_monthly_usd: number;
  tagline: string;
  features: string[];
  scans_per_month: number;
  tier: number;
  paid: boolean;
}

export interface PlansResponse {
  plans: Plan[];
  currency: string;
  interval: string;
  checkout_enabled: boolean;
}

export interface BillingStatus {
  plan: Plan;
  subscription_status: string | null;
  has_customer: boolean;
  checkout_enabled: boolean;
}

export interface Usage {
  plan: string;
  scans_used: number;
  scans_per_month: number;
  remaining: number;
}

export interface HistoryEvent {
  event_type: string;
  plan: string | null;
  created_at: string | null;
}

export interface HistoryResponse {
  plan: string;
  events: HistoryEvent[];
  count: number;
}

export const fetchPlans = async (): Promise<PlansResponse> =>
  (await api.get("/billing/plans")).data;

export const fetchStatus = async (): Promise<BillingStatus> =>
  (await api.get("/billing/status")).data;

export const fetchUsage = async (): Promise<Usage> =>
  (await api.get("/billing/usage")).data;

export const fetchHistory = async (): Promise<HistoryResponse> =>
  (await api.get("/billing/history")).data;

/** Create a Checkout Session server-side and follow the returned URL. */
export const startCheckout = async (planId: string): Promise<string> =>
  (await api.post("/billing/checkout", { plan: planId })).data.url;

/** Open the Stripe customer portal (cards, cancellation, invoices). */
export const openPortal = async (): Promise<string> =>
  (await api.post("/billing/portal")).data.url;

/**
 * The export needs an Authorization header, so a plain <a> can't fetch it.
 * Pull the CSV with the axios client and hand it to the browser as a blob.
 */
export const downloadHistoryCsv = async (): Promise<void> => {
  const res = await api.get("/billing/history/export", { responseType: "text" });
  const blob = new Blob([res.data as unknown as string], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "lattice-billing-history.csv";
  a.click();
  URL.revokeObjectURL(url);
};

/** FastAPI error payload → the human-readable string, whatever the shape. */
export const errorDetail = (err: unknown): string => {
  const anyErr = err as {
    response?: { data?: { detail?: unknown } };
    message?: string;
  };
  const detail = anyErr?.response?.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg);
  return anyErr?.message || "Something went wrong";
};
