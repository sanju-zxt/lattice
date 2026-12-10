"use client";
import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import api from "@/lib/api";

const TABS = [
  { id: "profile", label: "Profile", icon: "👤" },
  { id: "api-keys", label: "API Keys", icon: "🔑" },
  { id: "webhooks", label: "Webhooks", icon: "🔗" },
  { id: "notifications", label: "Notifications", icon: "🔔" },
  { id: "billing", label: "Billing", icon: "💳" },
  { id: "danger", label: "Danger Zone", icon: "⚠️" },
];

export default function SettingsPage() {
  const router = useRouter();
  const [activeTab, setActiveTab] = useState("profile");
  const [loading, setLoading] = useState(true);
  const [user, setUser] = useState<any>(null);

  // Profile state
  const [profile, setProfile] = useState({
    full_name: "",
    email: "",
    company_name: "",
  });
  const [password, setPassword] = useState({
    current: "",
    new: "",
    confirm: "",
  });
  const [profileMsg, setProfileMsg] = useState("");
  const [profileSaving, setProfileSaving] = useState(false);

  // API Keys state
  const [apiKeys, setApiKeys] = useState<any[]>([]);
  const [newKeyName, setNewKeyName] = useState("");
  const [newKey, setNewKey] = useState("");
  const [keyMsg, setKeyMsg] = useState("");
  const [keyLoading, setKeyLoading] = useState(false);

  // Webhooks state
  const [webhooks, setWebhooks] = useState<any[]>([]);
  const [newWebhook, setNewWebhook] = useState({
    url: "",
    events: [] as string[],
    secret: "",
  });
  const [webhookMsg, setWebhookMsg] = useState("");
  const [webhookLoading, setWebhookLoading] = useState(false);
  const [testResult, setTestResult] = useState<any>(null);

  // Notifications state
  const [notifications, setNotifications] = useState({
    email: {
      scan_completed: true,
      scan_failed: true,
      certificate_expiring: true,
      key_rotation: true,
      billing_alerts: true,
      security_alerts: true,
    },
    slack: {
      scan_completed: false,
      scan_failed: true,
      certificate_expiring: true,
      key_rotation: false,
      billing_alerts: true,
      security_alerts: true,
    },
    slack_webhook_url: "",
  });
  const [notifMsg, setNotifMsg] = useState("");
  const [notifSaving, setNotifSaving] = useState(false);

  // Billing state
  const [billing, setBilling] = useState<any>(null);
  const [usage, setUsage] = useState<any>(null);
  const [plans, setPlans] = useState<any[]>([]);
  const [billingLoading, setBillingLoading] = useState(false);

  // Danger zone state
  const [deleteConfirm, setDeleteConfirm] = useState("");
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteMsg, setDeleteMsg] = useState("");

  const fetchUser = async () => {
    try {
      const { data } = await api.get("/auth/me");
      setUser(data);
      setProfile({
        full_name: data.full_name || "",
        email: data.email || "",
        company_name: data.company_name || "",
      });
    } catch (e) {
      router.push("/login");
    } finally {
      setLoading(false);
    }
  };

  const fetchApiKeys = async () => {
    try {
      const { data } = await api.get("/settings/api-keys");
      setApiKeys(data.keys || []);
    } catch (e) {
      // Endpoint might not exist yet
    }
  };

  const fetchWebhooks = async () => {
    try {
      const { data } = await api.get("/settings/webhooks");
      setWebhooks(data.webhooks || []);
    } catch (e) {
      // Endpoint might not exist yet
    }
  };

  const fetchNotifications = async () => {
    try {
      const { data } = await api.get("/settings/notifications");
      if (data) setNotifications(data);
    } catch (e) {
      // Endpoint might not exist yet
    }
  };

  const fetchBilling = async () => {
    setBillingLoading(true);
    try {
      const [{ data: billingData }, { data: usageData }, { data: plansData }] = await Promise.all([
        api.get("/billing/status"),
        api.get("/billing/usage"),
        api.get("/billing/plans"),
      ]);
      setBilling(billingData);
      setUsage(usageData);
      setPlans(plansData.plans || []);
    } catch (e) {
      // Handle error
    } finally {
      setBillingLoading(false);
    }
  };

  useEffect(() => {
    fetchUser();
    fetchApiKeys();
    fetchWebhooks();
    fetchNotifications();
    fetchBilling();
  }, []);

  // Profile handlers
  const saveProfile = async () => {
    setProfileSaving(true);
    setProfileMsg("");
    try {
      await api.put("/settings/profile", profile);
      setProfileMsg("Profile saved successfully");
      fetchUser();
    } catch (err: any) {
      setProfileMsg(err.response?.data?.detail || "Failed to save profile");
    } finally {
      setProfileSaving(false);
    }
  };

  const changePassword = async () => {
    if (password.new !== password.confirm) {
      setProfileMsg("New passwords do not match");
      return;
    }
    setProfileSaving(true);
    setProfileMsg("");
    try {
      await api.post("/settings/password", {
        current_password: password.current,
        new_password: password.new,
      });
      setProfileMsg("Password changed successfully");
      setPassword({ current: "", new: "", confirm: "" });
    } catch (err: any) {
      setProfileMsg(err.response?.data?.detail || "Failed to change password");
    } finally {
      setProfileSaving(false);
    }
  };

  // API Key handlers
  const createApiKey = async () => {
    if (!newKeyName.trim()) return;
    setKeyLoading(true);
    setKeyMsg("");
    try {
      const { data } = await api.post("/settings/api-keys", { name: newKeyName });
      setNewKey(data.key); // Only shown once!
      setKeyMsg(`Key created! Copy it now — it won't be shown again.`);
      setNewKeyName("");
      fetchApiKeys();
    } catch (err: any) {
      setKeyMsg(err.response?.data?.detail || "Failed to create key");
    } finally {
      setKeyLoading(false);
    }
  };

  const revokeApiKey = async (keyId: string) => {
    if (!window.confirm("Revoke this API key? This cannot be undone.")) return;
    try {
      await api.delete(`/settings/api-keys/${keyId}`);
      setKeyMsg("Key revoked");
      fetchApiKeys();
    } catch (err: any) {
      setKeyMsg(err.response?.data?.detail || "Failed to revoke key");
    }
  };

  const copyToClipboard = (text: string, label: string) => {
    navigator.clipboard.writeText(text);
    setKeyMsg(`${label} copied to clipboard`);
  };

  // Webhook handlers
  const createWebhook = async () => {
    if (!newWebhook.url.trim()) return;
    setWebhookLoading(true);
    setWebhookMsg("");
    try {
      const { data } = await api.post("/settings/webhooks", newWebhook);
      setWebhookMsg("Webhook created");
      setNewWebhook({ url: "", events: [], secret: "" });
      fetchWebhooks();
    } catch (err: any) {
      setWebhookMsg(err.response?.data?.detail || "Failed to create webhook");
    } finally {
      setWebhookLoading(false);
    }
  };

  const testWebhook = async (wh: any) => {
    try {
      const { data } = await api.post(`/settings/webhooks/${wh.id}/test`);
      setTestResult({ success: true, ...data });
    } catch (err: any) {
      setTestResult({ success: false, error: err.response?.data?.detail || err.message });
    }
  };

  const deleteWebhook = async (id: string) => {
    if (!window.confirm("Delete this webhook?")) return;
    try {
      await api.delete(`/settings/webhooks/${id}`);
      fetchWebhooks();
    } catch (err: any) {
      setWebhookMsg(err.response?.data?.detail || "Failed to delete webhook");
    }
  };

  const handleWebhookEventChange = (event: string, checked: boolean) => {
    setNewWebhook(prev => ({
      ...prev,
      events: checked ? [...prev.events, event] : prev.events.filter(e => e !== event),
    }));
  };

  // Notification handlers
  const saveNotifications = async () => {
    setNotifSaving(true);
    setNotifMsg("");
    try {
      await api.put("/settings/notifications", notifications);
      setNotifMsg("Notification preferences saved");
    } catch (err: any) {
      setNotifMsg(err.response?.data?.detail || "Failed to save preferences");
    } finally {
      setNotifSaving(false);
    }
  };

  const handleNotificationChange = (channel: "email" | "slack", event: string, checked: boolean) => {
    setNotifications(prev => ({
      ...prev,
      [channel]: { ...prev[channel], [event]: checked },
    }));
  };

  // Billing handlers
  const handleUpgrade = async (planId: string) => {
    try {
      const url = await api.post("/billing/checkout", { plan: planId });
      window.location.href = url.data.url;
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to start checkout");
    }
  };

  const handlePortal = async () => {
    try {
      const url = await api.post("/billing/portal");
      window.location.href = url.data.url;
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to open portal");
    }
  };

  // Danger zone handlers
  const deleteAccount = async () => {
    if (deleteConfirm !== "DELETE") {
      setDeleteMsg("Type DELETE to confirm");
      return;
    }
    setDeleteLoading(true);
    setDeleteMsg("");
    try {
      await api.delete("/settings/account");
      localStorage.removeItem("lattice_token");
      router.push("/");
    } catch (err: any) {
      setDeleteMsg(err.response?.data?.detail || "Failed to delete account");
    } finally {
      setDeleteLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-lattice-bg grid place-items-center">
        <div className="eyebrow fade-up">Loading settings…</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-lattice-bg text-lattice-text">
      <nav className="border-b border-lattice-line">
        <div className="max-w-6xl mx-auto px-6 h-14 flex items-center justify-between">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <span className="panel h-7 w-7 grid place-items-center text-lattice-cyan text-xs">▲</span>
            <span className="font-semibold tracking-tight">Lattice</span>
            <span className="eyebrow hidden sm:block">Settings</span>
          </Link>
          <Link href="/dashboard" className="btn btn-ghost">← Dashboard</Link>
        </div>
      </nav>

      <div className="max-w-6xl mx-auto px-6 py-10">
        <header className="mb-8 fade-up">
          <h1 className="text-2xl md:text-3xl font-semibold tracking-tight">Settings</h1>
          <p className="text-lattice-muted text-sm mt-2">Manage your account, keys, integrations, and billing.</p>
        </header>

        {/* Tab Navigation */}
        <div className="border-b border-lattice-line mb-6">
          <nav className="flex gap-1 overflow-x-auto pb-1" role="tablist">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                role="tab"
                aria-selected={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-4 py-3 text-sm font-medium whitespace-nowrap transition-colors rounded-t-lg border-b-2 ${
                  activeTab === tab.id
                    ? "border-lattice-cyan text-lattice-cyan"
                    : "border-transparent text-lattice-muted hover:text-lattice-text hover:border-lattice-line"
                }`}
              >
                <span aria-hidden="true">{tab.icon}</span>
                {tab.label}
              </button>
            ))}
          </nav>
        </div>

        {/* Profile Tab */}
        {activeTab === "profile" && (
          <div className="space-y-6" role="tabpanel">
            <section className="panel p-6">
              <div className="eyebrow">Profile Information</div>
              <h2 className="mt-1.5 text-base font-semibold">Basic details</h2>
              <div className="mt-5 grid gap-4 md:grid-cols-2">
                <div>
                  <label className="eyebrow mb-2 block">Full name</label>
                  <input
                    type="text"
                    value={profile.full_name}
                    onChange={(e) => setProfile({ ...profile, full_name: e.target.value })}
                    className="field"
                    placeholder="John Doe"
                  />
                </div>
                <div>
                  <label className="eyebrow mb-2 block">Email</label>
                  <input
                    type="email"
                    value={profile.email}
                    onChange={(e) => setProfile({ ...profile, email: e.target.value })}
                    className="field"
                    placeholder="john@company.com"
                  />
                </div>
                <div>
                  <label className="eyebrow mb-2 block">Company</label>
                  <input
                    type="text"
                    value={profile.company_name}
                    onChange={(e) => setProfile({ ...profile, company_name: e.target.value })}
                    className="field"
                    placeholder="Acme Corp"
                  />
                </div>
              </div>
              {profileMsg && (
                <div className={`mt-4 p-3 rounded text-sm ${profileMsg.includes("Failed") ? "text-lattice-crit bg-lattice-crit/10 border border-lattice-crit/20" : "text-lattice-ok bg-lattice-ok/10 border border-lattice-ok/20"}`}>
                  {profileMsg}
                </div>
              )}
              <button onClick={saveProfile} disabled={profileSaving} className="btn btn-primary mt-5">
                {profileSaving ? "Saving…" : "Save changes"}
              </button>
            </section>

            <section className="panel p-6">
              <div className="eyebrow">Security</div>
              <h2 className="mt-1.5 text-base font-semibold">Change password</h2>
              <div className="mt-5 grid gap-4">
                <div>
                  <label className="eyebrow mb-2 block">Current password</label>
                  <input
                    type="password"
                    value={password.current}
                    onChange={(e) => setPassword({ ...password, current: e.target.value })}
                    className="field"
                  />
                </div>
                <div>
                  <label className="eyebrow mb-2 block">New password</label>
                  <input
                    type="password"
                    value={password.new}
                    onChange={(e) => setPassword({ ...password, new: e.target.value })}
                    className="field"
                    minLength={8}
                  />
                </div>
                <div>
                  <label className="eyebrow mb-2 block">Confirm new password</label>
                  <input
                    type="password"
                    value={password.confirm}
                    onChange={(e) => setPassword({ ...password, confirm: e.target.value })}
                    className="field"
                  />
                </div>
              </div>
              <button onClick={changePassword} disabled={profileSaving} className="btn btn-ghost mt-5">
                {profileSaving ? "Changing…" : "Change password"}
              </button>
            </section>
          </div>
        )}

        {/* API Keys Tab */}
        {activeTab === "api-keys" && (
          <div className="space-y-6" role="tabpanel">
            <section className="panel p-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="eyebrow">API Keys</div>
                  <h2 className="mt-1.5 text-base font-semibold">Manage your API credentials</h2>
                </div>
              </div>
              <p className="mt-2 text-sm text-lattice-muted">
                API keys are used to authenticate with the Lattice API. Keys are shown only once at creation — store them securely.
              </p>

              <div className="mt-5 flex flex-col gap-3 sm:flex-row">
                <input
                  type="text"
                  value={newKeyName}
                  onChange={(e) => setNewKeyName(e.target.value)}
                  placeholder="Key name (e.g., production-server)"
                  className="field flex-1"
                />
                <button onClick={createApiKey} disabled={keyLoading || !newKeyName.trim()} className="btn btn-primary">
                  {keyLoading ? "Creating…" : "Create key"}
                </button>
              </div>

              {keyMsg && (
                <div className={`mt-4 p-3 rounded text-sm ${keyMsg.includes("Failed") ? "text-lattice-crit bg-lattice-crit/10 border border-lattice-crit/20" : "text-lattice-ok bg-lattice-ok/10 border border-lattice-ok/20"}`}>
                  {keyMsg}
                </div>
              )}

              {newKey && (
                <div className="mt-4 panel-2 p-4 border border-lattice-warn/30">
                  <div className="flex items-center justify-between">
                    <div className="eyebrow text-lattice-warn">New API Key (shown once)</div>
                    <button onClick={() => copyToClipboard(newKey, "Key")} className="btn btn-ghost text-xs">
                      Copy
                    </button>
                  </div>
                  <div className="mt-2 font-mono text-xs break-all bg-lattice-bg p-3 rounded">{newKey}</div>
                  <p className="mt-2 text-xs text-lattice-dim">Save this key now. It cannot be recovered.</p>
                </div>
              )}

              <div className="mt-6">
                <h3 className="font-semibold text-sm">Existing keys</h3>
                {apiKeys.length ? (
                  <div className="mt-4 overflow-x-auto">
                    <table className="tbl">
                      <thead>
                        <tr>
                          <th className="first:pl-0 last:pr-0">Name</th>
                          <th className="first:pl-0 last:pr-0">Prefix</th>
                          <th className="first:pl-0 last:pr-0">Created</th>
                          <th className="first:pl-0 last:pr-0">Last used</th>
                          <th className="first:pl-0 last:pr-0 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {apiKeys.map((key: any) => (
                          <tr key={key.id}>
                            <td className="first:pl-0 last:pr-0">{key.name}</td>
                            <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{key.prefix}••••••••</td>
                            <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{key.created_at ? new Date(key.created_at).toLocaleDateString() : "—"}</td>
                            <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{key.last_used ? new Date(key.last_used).toLocaleDateString() : "Never"}</td>
                            <td className="first:pl-0 last:pr-0 text-right">
                              <button
                                onClick={() => revokeApiKey(key.id)}
                                className="text-xs text-lattice-muted transition-colors hover:text-lattice-crit hover:underline underline-offset-4"
                              >
                                Revoke
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="mt-4 text-sm text-lattice-dim">No API keys created yet.</p>
                )}
              </div>
            </section>
          </div>
        )}

        {/* Webhooks Tab */}
        {activeTab === "webhooks" && (
          <div className="space-y-6" role="tabpanel">
            <section className="panel p-6">
              <div className="flex items-center justify-between">
                <div>
                  <div className="eyebrow">Webhooks</div>
                  <h2 className="mt-1.5 text-base font-semibold">Receive real-time event notifications</h2>
                </div>
              </div>
              <p className="mt-2 text-sm text-lattice-muted">
                Configure HTTPS endpoints to receive events like scan completions, certificate expirations, and billing alerts.
              </p>

              <div className="mt-5 panel-2 p-4">
                <h3 className="font-semibold">Create webhook</h3>
                <div className="mt-4 grid gap-4">
                  <div>
                    <label className="eyebrow mb-2 block">Target URL</label>
                    <input
                      type="url"
                      value={newWebhook.url}
                      onChange={(e) => setNewWebhook({ ...newWebhook, url: e.target.value })}
                      placeholder="https://your-app.com/webhooks/lattice"
                      className="field"
                      required
                    />
                  </div>
                  <div>
                    <label className="eyebrow mb-2 block">Secret (optional)</label>
                    <input
                      type="text"
                      value={newWebhook.secret}
                      onChange={(e) => setNewWebhook({ ...newWebhook, secret: e.target.value })}
                      placeholder="HMAC secret for signature verification"
                      className="field"
                    />
                  </div>
                  <fieldset>
                    <legend className="eyebrow mb-2 block">Events to receive</legend>
                    <div className="grid gap-2 sm:grid-cols-2 md:grid-cols-3">
                      {[
                        { id: "scan_completed", label: "Scan completed" },
                        { id: "scan_failed", label: "Scan failed" },
                        { id: "certificate_expiring", label: "Certificate expiring" },
                        { id: "key_rotation", label: "Key rotation" },
                        { id: "billing_alerts", label: "Billing alerts" },
                        { id: "security_alerts", label: "Security alerts" },
                      ].map((evt) => (
                        <label key={evt.id} className="flex items-center gap-2 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={newWebhook.events.includes(evt.id)}
                            onChange={(e) => handleWebhookEventChange(evt.id, e.target.checked)}
                            className="rounded border-lattice-line bg-lattice-bg"
                          />
                          <span className="text-sm">{evt.label}</span>
                        </label>
                      ))}
                    </div>
                  </fieldset>
                </div>
                <button onClick={createWebhook} disabled={webhookLoading || !newWebhook.url.trim()} className="btn btn-primary mt-4">
                  {webhookLoading ? "Creating…" : "Create webhook"}
                </button>
              </div>

              {webhookMsg && (
                <div className={`mt-4 p-3 rounded text-sm ${webhookMsg.includes("Failed") ? "text-lattice-crit bg-lattice-crit/10 border border-lattice-crit/20" : "text-lattice-ok bg-lattice-ok/10 border border-lattice-ok/20"}`}>
                  {webhookMsg}
                </div>
              )}

              <div className="mt-6">
                <h3 className="font-semibold text-sm">Configured webhooks</h3>
                {webhooks.length ? (
                  <div className="mt-4 overflow-x-auto">
                    <table className="tbl">
                      <thead>
                        <tr>
                          <th className="first:pl-0 last:pr-0">URL</th>
                          <th className="first:pl-0 last:pr-0">Events</th>
                          <th className="first:pl-0 last:pr-0">Status</th>
                          <th className="first:pl-0 last:pr-0">Last delivery</th>
                          <th className="first:pl-0 last:pr-0 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody>
                        {webhooks.map((wh: any) => (
                          <tr key={wh.id}>
                            <td className="first:pl-0 last:pr-0 tnum text-xs break-all max-w-xs">{wh.url}</td>
                            <td className="first:pl-0 last:pr-0 text-xs text-lattice-muted">{wh.events.join(", ")}</td>
                            <td className="first:pl-0 last:pr-0">
                              <span className={`pill ${wh.active ? "pill-ok" : "pill-crit"}`}>{wh.active ? "Active" : "Disabled"}</span>
                            </td>
                            <td className="first:pl-0 last:pr-0 tnum text-xs text-lattice-muted">{wh.last_delivery ? new Date(wh.last_delivery).toLocaleString() : "Never"}</td>
                            <td className="first:pl-0 last:pr-0 text-right whitespace-nowrap">
                              <button
                                onClick={() => testWebhook(wh)}
                                className="text-xs text-lattice-muted transition-colors hover:text-lattice-cyan hover:underline underline-offset-4 mr-3"
                              >
                                Test
                              </button>
                              <button
                                onClick={() => deleteWebhook(wh.id)}
                                className="text-xs text-lattice-muted transition-colors hover:text-lattice-crit hover:underline underline-offset-4"
                              >
                                Delete
                              </button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="mt-4 text-sm text-lattice-dim">No webhooks configured.</p>
                )}
              </div>

              {testResult && (
                <div className={`mt-4 panel-2 p-4 ${testResult.success ? "border-lattice-ok/30" : "border-lattice-crit/30"}`}>
                  <div className="flex items-center gap-2">
                    <span className={testResult.success ? "text-lattice-ok" : "text-lattice-crit"}>
                      {testResult.success ? "✓" : "✗"}
                    </span>
                    <strong>{testResult.success ? "Test successful" : "Test failed"}</strong>
                  </div>
                  {testResult.response && (
                    <pre className="mt-2 text-xs text-lattice-muted overflow-auto">{JSON.stringify(testResult.response, null, 2)}</pre>
                  )}
                  {testResult.error && (
                    <pre className="mt-2 text-xs text-lattice-crit overflow-auto">{testResult.error}</pre>
                  )}
                </div>
              )}
            </section>
          </div>
        )}

        {/* Notifications Tab */}
        {activeTab === "notifications" && (
          <div className="space-y-6" role="tabpanel">
            <section className="panel p-6">
              <div className="eyebrow">Notifications</div>
              <h2 className="mt-1.5 text-base font-semibold">Configure how you're notified about events</h2>
              <p className="mt-2 text-sm text-lattice-muted">
                Toggle email and Slack notifications for each event type. Slack requires a webhook URL configured in Webhooks.
              </p>

              {notifMsg && (
                <div className={`mt-4 p-3 rounded text-sm ${notifMsg.includes("Failed") ? "text-lattice-crit bg-lattice-crit/10 border border-lattice-crit/20" : "text-lattice-ok bg-lattice-ok/10 border border-lattice-ok/20"}`}>
                  {notifMsg}
                </div>
              )}

              <div className="mt-6 overflow-x-auto">
                <table className="tbl">
                  <thead>
                    <tr>
                      <th className="first:pl-0 last:pr-0">Event</th>
                      <th className="first:pl-0 last:pr-0">Description</th>
                      <th className="first:pl-0 last:pr-0 text-center">Email</th>
                      <th className="first:pl-0 last:pr-0 text-center">Slack</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      { id: "scan_completed", label: "Scan completed", desc: "A scan finishes successfully" },
                      { id: "scan_failed", label: "Scan failed", desc: "A scan encounters an error" },
                      { id: "certificate_expiring", label: "Certificate expiring", desc: "A certificate is within 30 days of expiry" },
                      { id: "key_rotation", label: "Key rotation", desc: "A managed key is rotated" },
                      { id: "billing_alerts", label: "Billing alerts", desc: "Usage limits, payment issues, plan changes" },
                      { id: "security_alerts", label: "Security alerts", desc: "Revoked keys, failed verifications, policy violations" },
                    ].map((evt) => (
                      <tr key={evt.id}>
                        <td className="first:pl-0 last:pr-0 font-medium">{evt.label}</td>
                        <td className="first:pl-0 last:pr-0 text-sm text-lattice-muted">{evt.desc}</td>
                        <td className="first:pl-0 last:pr-0 text-center">
                          <input
                            type="checkbox"
                            checked={notifications.email[evt.id]}
                            onChange={(e) => handleNotificationChange("email", evt.id, e.target.checked)}
                            className="rounded border-lattice-line bg-lattice-bg"
                          />
                        </td>
                        <td className="first:pl-0 last:pr-0 text-center">
                          <input
                            type="checkbox"
                            checked={notifications.slack[evt.id]}
                            onChange={(e) => handleNotificationChange("slack", evt.id, e.target.checked)}
                            className="rounded border-lattice-line bg-lattice-bg"
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="mt-6 panel-2 p-4">
                <label className="eyebrow mb-2 block">Slack webhook URL</label>
                <input
                  type="url"
                  value={notifications.slack_webhook_url}
                  onChange={(e) => setNotifications(prev => ({ ...prev, slack_webhook_url: e.target.value }))}
                  placeholder="https://hooks.slack.com/services/..."
                  className="field"
                />
                <p className="mt-2 text-xs text-lattice-dim">Set this in the Webhooks tab for full Slack integration.</p>
              </div>

              <button onClick={saveNotifications} disabled={notifSaving} className="btn btn-primary mt-6">
                {notifSaving ? "Saving…" : "Save preferences"}
              </button>
            </section>
          </div>
        )}

        {/* Billing Tab */}
        {activeTab === "billing" && (
          <div className="space-y-6" role="tabpanel">
            {billing && (
              <section className="panel p-6">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="eyebrow">Current Plan</div>
                    <h2 className="mt-1.5 text-base font-semibold">{billing.plan?.name || "Starter"}</h2>
                  </div>
                  <span className={`pill ${billing.plan?.paid ? "pill-accent" : "pill-ok"}`}>
                    {billing.plan?.paid ? "Paid" : "Free"}
                  </span>
                </div>
                <div className="mt-4 grid gap-4 md:grid-cols-3">
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Monthly scans</div>
                    <div className="tnum text-2xl mt-1">{usage?.scans_used || 0} / {usage?.scans_per_month || "∞"}</div>
                    <div className="mt-2 h-2 bg-lattice-line rounded overflow-hidden">
                      <div
                        className="h-full bg-lattice-cyan"
                        style={{ width: usage?.scans_per_month ? `${Math.min(100, (usage.scans_used / usage.scans_per_month) * 100)}%` : "0%" }}
                      />
                    </div>
                  </div>
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Subscription status</div>
                    <div className="tnum text-2xl mt-1 capitalize">{billing.subscription_status || "none"}</div>
                  </div>
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Customer portal</div>
                    <button onClick={handlePortal} className="btn btn-ghost mt-4 w-full">Manage subscription</button>
                  </div>
                </div>
              </section>
            )}

            <section className="panel p-6">
              <div className="eyebrow">Available Plans</div>
              <h2 className="mt-1.5 text-base font-semibold">Upgrade or downgrade your plan</h2>
              {billingLoading ? (
                <div className="mt-4 text-center text-lattice-dim">Loading plans…</div>
              ) : (
                <div className="mt-4 grid gap-4 md:grid-cols-3">
                  {plans.map((plan: any) => (
                    <div
                      key={plan.id}
                      className={`panel p-5 ${billing?.plan?.id === plan.id ? "border-lattice-cyan/50" : ""}`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="eyebrow">{plan.name}</span>
                        {billing?.plan?.id === plan.id && <span className="pill pill-accent">Current</span>}
                      </div>
                      <div className="mt-4 flex items-baseline gap-1.5">
                        <span className="tnum text-3xl font-semibold">${plan.price_monthly_usd}</span>
                        <span className="text-sm text-lattice-dim">/month</span>
                      </div>
                      <p className="mt-2 text-sm text-lattice-muted">{plan.tagline}</p>
                      <ul className="mt-4 space-y-2 text-sm">
                        {plan.features.map((f: string) => (
                          <li key={f} className="flex gap-2 text-lattice-muted">
                            <span className="text-lattice-cyan">✓</span>
                            <span>{f}</span>
                          </li>
                        ))}
                      </ul>
                      <div className="mt-5">
                        {billing?.plan?.id === plan.id ? (
                          <button className="btn btn-ghost w-full" disabled>Current plan</button>
                        ) : plan.paid ? (
                          <button
                            onClick={() => handleUpgrade(plan.id)}
                            className="btn btn-primary w-full"
                          >
                            Upgrade to {plan.name}
                          </button>
                        ) : (
                          <button
                            onClick={() => handleUpgrade(plan.id)}
                            className="btn btn-primary w-full"
                          >
                            Start free
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>

            {usage && (
              <section className="panel p-6">
                <div className="eyebrow">Usage Details</div>
                <h2 className="mt-1.5 text-base font-semibold">Current period usage</h2>
                <div className="mt-4 grid gap-4 md:grid-cols-2">
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Scans used</div>
                    <div className="tnum text-2xl mt-1">{usage.scans_used}</div>
                  </div>
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Scans remaining</div>
                    <div className="tnum text-2xl mt-1 text-lattice-ok">{usage.remaining}</div>
                  </div>
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Plan limit</div>
                    <div className="tnum text-2xl mt-1">{usage.scans_per_month === -1 ? "Unlimited" : usage.scans_per_month}</div>
                  </div>
                  <div className="panel-2 p-4">
                    <div className="eyebrow">Period</div>
                    <div className="text-xl mt-1">Monthly (resets 1st)</div>
                  </div>
                </div>
              </section>
            )}
          </div>
        )}

        {/* Danger Zone Tab */}
        {activeTab === "danger" && (
          <div className="space-y-6" role="tabpanel">
            <section className="panel p-6 border-lattice-crit/30">
              <div className="flex items-center gap-3">
                <span className="text-2xl">⚠️</span>
                <div>
                  <div className="eyebrow text-lattice-crit">Danger Zone</div>
                  <h2 className="mt-1.5 text-base font-semibold">Irreversible actions</h2>
                </div>
              </div>
              <p className="mt-3 text-sm text-lattice-muted">
                These actions cannot be undone. Please read carefully before proceeding.
              </p>

              <div className="mt-6 panel-2 p-4 border border-lattice-crit/30">
                <h3 className="font-semibold text-lattice-crit">Delete Account</h3>
                <p className="mt-2 text-sm text-lattice-muted">
                  Permanently delete your account and all associated data. This includes:
                </p>
                <ul className="mt-2 space-y-1 text-sm text-lattice-muted">
                  <li>• All scan history and results</li>
                  <li>• All API keys and webhooks</li>
                  <li>• All certificates and keys</li>
                  <li>• All billing history</li>
                </ul>
                <p className="mt-3 text-sm text-lattice-crit">
                  This action is irreversible. Type <code className="bg-lattice-bg px-1 rounded">DELETE</code> to confirm.
                </p>
                <div className="mt-4 flex gap-3">
                  <input
                    type="text"
                    value={deleteConfirm}
                    onChange={(e) => setDeleteConfirm(e.target.value)}
                    placeholder="Type DELETE to confirm"
                    className="field flex-1 font-mono"
                  />
                  <button
                    onClick={deleteAccount}
                    disabled={deleteLoading || deleteConfirm !== "DELETE"}
                    className="btn bg-lattice-crit text-white hover:bg-lattice-crit/80"
                  >
                    {deleteLoading ? "Deleting…" : "Delete my account"}
                  </button>
                </div>
                {deleteMsg && (
                  <p className={`mt-3 text-sm ${deleteMsg.includes("Failed") ? "text-lattice-crit" : "text-lattice-ok"}`}>
                    {deleteMsg}
                  </p>
                )}
              </div>
            </section>
          </div>
        )}
      </div>
    </div>
  );
}