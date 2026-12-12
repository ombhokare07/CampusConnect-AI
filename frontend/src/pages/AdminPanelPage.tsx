import { FormEvent, useCallback, useEffect, useState } from "react";
import { Activity, Check, ClipboardList, KeyRound, Plus, Radio, RefreshCw, Send, ShieldCheck, Smartphone, Users, X } from "lucide-react";
import { useAuth } from "@/contexts/AuthContext";
import { apiRequest } from "@/lib/api";
import type { AnnouncementCategory, AnnouncementPriority, User } from "@/types";

type Overview = { pending_reviews: number; active_devices: number; failed_processing_jobs: number; approved_sources: number; whatsapp_status: string };
type Device = { id: string; device_id: string; device_name: string; is_active: boolean; last_heartbeat_at: string | null; last_sync_status: string; messages_uploaded: number };
type Source = { id: string; source_type: string; source_name: string; is_approved: boolean };
type Review = { id: string; announcement_title: string; reason: string; created_at: string };
type WhatsAppStatus = { status: string; configured: boolean; webhook_endpoint: string; phone_number_id_configured: boolean; access_token_configured: boolean; app_secret_configured: boolean; verification_token_configured: boolean; limitations: string[] };
type ProvisionedDevice = { device: Device; device_token: string };

const categories: AnnouncementCategory[] = ["Internship", "Placement", "Hackathon", "Competition", "Workshop", "Seminar", "Technical Event", "Cultural Activity", "Sports", "Academic Notice", "Examination", "Assignment", "Scholarship", "General Announcement", "Other"];
const priorities: AnnouncementPriority[] = ["Critical", "High", "Medium", "Low"];
const displayDate = (value: string | null) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value)) : "Never";

export function AdminPanelPage() {
  const { isStaff, isAdminOrHod, user } = useAuth();
  const [overview, setOverview] = useState<Overview | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [devices, setDevices] = useState<Device[]>([]);
  const [sources, setSources] = useState<Source[]>([]);
  const [reviews, setReviews] = useState<Review[]>([]);
  const [whatsapp, setWhatsapp] = useState<WhatsAppStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [deviceToken, setDeviceToken] = useState<ProvisionedDevice | null>(null);

  const canPublish = user?.role === "admin" || user?.role === "hod" || user?.role === "faculty";
  const canProvision = user?.role === "admin";

  const load = useCallback(async () => {
    if (!isStaff) return;
    setError(null);
    try {
      const [nextOverview, nextSources, nextReviews] = await Promise.all([
        apiRequest<Overview>("/admin/overview"), apiRequest<Source[]>("/admin/sources"), apiRequest<Review[]>("/admin/review-queue"),
      ]);
      setOverview(nextOverview); setSources(nextSources); setReviews(nextReviews);
      if (isAdminOrHod) {
        const [accountData, deviceData] = await Promise.all([apiRequest<{ items: User[] }>("/users"), apiRequest<Device[]>("/devices")]);
        setUsers(accountData.items); setDevices(deviceData);
      }
      if (canPublish) setWhatsapp(await apiRequest<WhatsAppStatus>("/admin/integrations/whatsapp"));
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to load administration data."); }
  }, [canPublish, isAdminOrHod, isStaff]);

  useEffect(() => { void load(); }, [load]);

  const run = async (action: () => Promise<void>) => {
    setBusy(true); setError(null); setNotice(null);
    try { await action(); setNotice("Saved successfully."); await load(); }
    catch (err) { setError(err instanceof Error ? err.message : "Action failed."); }
    finally { setBusy(false); }
  };

  const submit = (event: FormEvent<HTMLFormElement>, action: (data: FormData) => Promise<void>) => {
    event.preventDefault(); const form = event.currentTarget;
    void run(async () => { await action(new FormData(form)); form.reset(); });
  };

  if (!isStaff) return <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600">Access restricted to Faculty, Moderators, HODs, and Administrators.</div>;

  return <div className="space-y-6">
    <div className="flex flex-wrap items-start justify-between gap-3"><div className="flex items-center gap-3"><div className="rounded-lg bg-indigo-50 p-2.5 text-indigo-600"><ShieldCheck className="h-6 w-6" /></div><div><h1 className="text-2xl font-bold text-slate-900">College Administration Portal</h1><p className="text-sm text-slate-500">Publish official notices, track sources, review AI output, and monitor collectors.</p></div></div><button onClick={() => void load()} className="inline-flex items-center gap-2 rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium hover:bg-slate-50"><RefreshCw className="h-4 w-4" /> Refresh</button></div>
    {error && <p className="rounded-lg border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">{error}</p>}{notice && <p className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700">{notice}</p>}

    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {[["Pending reviews", overview?.pending_reviews ?? 0, ClipboardList], ["Active collectors", overview?.active_devices ?? 0, Smartphone], ["Source labels marked approved", overview?.approved_sources ?? 0, Radio], ["Failed jobs", overview?.failed_processing_jobs ?? 0, Activity]].map(([label, value, Icon]) => { const MetricIcon = Icon as typeof ClipboardList; return <div key={label as string} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm"><MetricIcon className="mb-3 h-5 w-5 text-indigo-600" /><p className="text-2xl font-bold">{value as number}</p><p className="text-sm text-slate-500">{label as string}</p></div>; })}
    </div>

    {canPublish && <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"><h2 className="mb-4 flex items-center gap-2 font-semibold"><Send className="h-4 w-4 text-indigo-600" /> Publish an official announcement</h2><form className="grid gap-3 md:grid-cols-2" onSubmit={(event) => submit(event, async (data) => { await apiRequest("/ingestion/admin", { method: "POST", body: JSON.stringify({ title: data.get("title") || null, category: data.get("category") || null, priority: data.get("priority"), source_name: data.get("source_name"), message_text: data.get("message_text"), application_url: data.get("application_url") || null, is_pinned: data.get("is_pinned") === "on" }) }); })}><input name="title" placeholder="Announcement title (optional)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /><input name="source_name" required defaultValue="College Administration Portal" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /><select name="category" className="rounded-lg border border-slate-300 px-3 py-2 text-sm"><option value="">Let AI classify</option>{categories.map((category) => <option key={category}>{category}</option>)}</select><select name="priority" defaultValue="Medium" className="rounded-lg border border-slate-300 px-3 py-2 text-sm">{priorities.map((priority) => <option key={priority}>{priority}</option>)}</select><textarea name="message_text" required placeholder="Original official announcement content" className="min-h-28 rounded-lg border border-slate-300 px-3 py-2 text-sm md:col-span-2" /><input name="application_url" type="url" placeholder="Application URL (optional)" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /><label className="flex items-center gap-2 text-sm text-slate-600"><input name="is_pinned" type="checkbox" /> Pin as important</label><button disabled={busy} className="inline-flex w-fit items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"><Send className="h-4 w-4" /> Publish</button></form></section>}

    <div className="grid gap-6 xl:grid-cols-2">
      <section className="rounded-xl border border-slate-200 bg-white shadow-sm"><div className="flex items-center justify-between border-b border-slate-200 px-5 py-4"><h2 className="font-semibold">AI review queue</h2><span className="text-xs text-slate-500">{reviews.length} awaiting action</span></div><div className="divide-y divide-slate-100">{reviews.length === 0 ? <p className="p-5 text-sm text-slate-500">No pending AI reviews.</p> : reviews.map((review) => <div className="p-4" key={review.id}><p className="text-sm font-medium">{review.announcement_title}</p><p className="mt-1 text-xs text-slate-500">{review.reason.replace(/_/g, " ")} · {displayDate(review.created_at)}</p><div className="mt-3 flex gap-2"><button disabled={busy} onClick={() => void run(() => apiRequest(`/admin/review-queue/${review.id}/resolve`, { method: "POST", body: JSON.stringify({ status: "approved" }) }))} className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2.5 py-1.5 text-xs font-medium text-white"><Check className="h-3.5 w-3.5" /> Approve</button><button disabled={busy} onClick={() => void run(() => apiRequest(`/admin/review-queue/${review.id}/resolve`, { method: "POST", body: JSON.stringify({ status: "rejected" }) }))} className="inline-flex items-center gap-1 rounded-md border border-rose-200 px-2.5 py-1.5 text-xs font-medium text-rose-700"><X className="h-3.5 w-3.5" /> Reject</button></div></div>)}</div></section>
      <section className="rounded-xl border border-slate-200 bg-white shadow-sm"><div className="border-b border-slate-200 px-5 py-4"><h2 className="font-semibold">Source tracking</h2><p className="mt-1 text-xs text-slate-500">Source status is informational and does not limit ingestion. Android-collected announcements always require moderator review.</p></div><div className="divide-y divide-slate-100">{sources.map((source) => <div key={source.id} className="flex items-center justify-between gap-3 p-4"><div><p className="text-sm font-medium">{source.source_name}</p><p className="text-xs text-slate-500">{source.source_type}</p></div>{canPublish && <button disabled={busy} onClick={() => void run(() => apiRequest(`/admin/sources/${source.id}`, { method: "PATCH", body: JSON.stringify({ is_approved: !source.is_approved }) }))} className={source.is_approved ? "rounded-full bg-emerald-50 px-2 py-1 text-xs text-emerald-700" : "rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600"}>{source.is_approved ? "Marked approved" : "Not marked approved"}</button>}</div>)}{canPublish && <form className="flex gap-2 p-4" onSubmit={(event) => submit(event, async (data) => { await apiRequest("/admin/sources", { method: "POST", body: JSON.stringify({ source_type: "android_notification", source_name: data.get("source_name") }) }); })}><input name="source_name" required placeholder="Add tracked source name" className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm" /><button disabled={busy} className="rounded-lg bg-slate-900 px-3 py-2 text-white"><Plus className="h-4 w-4" /></button></form>}</div></section>
    </div>

    {isAdminOrHod && <section className="rounded-xl border border-slate-200 bg-white shadow-sm"><div className="border-b border-slate-200 px-5 py-4"><h2 className="flex items-center gap-2 font-semibold"><Smartphone className="h-4 w-4 text-indigo-600" /> Collector devices</h2></div>{canProvision && <form className="flex flex-wrap gap-2 border-b border-slate-100 p-4" onSubmit={(event) => submit(event, async (data) => { const result = await apiRequest<ProvisionedDevice>("/devices/provision", { method: "POST", body: JSON.stringify({ device_name: data.get("device_name"), app_version: data.get("app_version") || null }) }); setDeviceToken(result); })}><input name="device_name" required placeholder="Device name" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /><input name="app_version" placeholder="App version" className="rounded-lg border border-slate-300 px-3 py-2 text-sm" /><button disabled={busy} className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-sm font-medium text-white"><KeyRound className="h-4 w-4" /> Provision device</button></form>}{deviceToken && <div className="m-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-sm text-amber-900"><strong>Copy this token now — it will not be shown again.</strong><p className="mt-1 break-all font-mono text-xs">Device ID: {deviceToken.device.device_id}<br />Token: {deviceToken.device_token}</p></div>}<div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Device</th><th className="px-5 py-3">Health</th><th className="px-5 py-3">Last heartbeat</th><th className="px-5 py-3">Uploads</th></tr></thead><tbody className="divide-y divide-slate-100">{devices.map((device) => <tr key={device.id}><td className="px-5 py-3"><p className="font-medium">{device.device_name}</p><p className="text-xs text-slate-500">{device.device_id}</p></td><td className="px-5 py-3">{device.is_active ? device.last_sync_status : "revoked"}</td><td className="px-5 py-3 text-slate-600">{displayDate(device.last_heartbeat_at)}</td><td className="px-5 py-3">{device.messages_uploaded}</td></tr>)}</tbody></table></div></section>}

    {whatsapp && <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm"><div className="flex items-center gap-2"><Radio className="h-4 w-4 text-indigo-600" /><h2 className="font-semibold">Official WhatsApp Business Platform</h2><span className={whatsapp.configured ? "ml-auto rounded-full bg-emerald-50 px-2 py-1 text-xs text-emerald-700" : "ml-auto rounded-full bg-amber-50 px-2 py-1 text-xs text-amber-700"}>{whatsapp.status.replace(/_/g, " ")}</span></div><p className="mt-2 text-sm text-slate-600">Webhook: <code className="text-xs">{whatsapp.webhook_endpoint}</code></p><p className="mt-2 text-sm text-slate-600">Configuration: access token {whatsapp.access_token_configured ? "✓" : "—"}, phone ID {whatsapp.phone_number_id_configured ? "✓" : "—"}, app secret {whatsapp.app_secret_configured ? "✓" : "—"}, verify token {whatsapp.verification_token_configured ? "✓" : "—"}.</p><ul className="mt-3 list-disc space-y-1 pl-5 text-xs text-slate-500">{whatsapp.limitations.map((item) => <li key={item}>{item}</li>)}</ul></section>}

    {user?.role === "admin" && <section className="rounded-xl border border-amber-200 bg-amber-50 p-5"><h2 className="font-semibold text-amber-950">Retention cleanup</h2><p className="mt-1 max-w-3xl text-sm text-amber-900">Archives announcements older than the approved retention period and permanently removes expired personal notifications and operational logs. Original announcement source records are preserved.</p><button disabled={busy} onClick={() => { if (window.confirm("Run the configured retention cleanup now? This permanently removes only expired notification and operational-log records.")) void run(() => apiRequest("/admin/data-retention/run", { method: "POST" })); }} className="mt-3 rounded-lg border border-amber-300 bg-white px-3 py-2 text-sm font-semibold text-amber-900 disabled:opacity-50">Run configured cleanup</button></section>}

    {isAdminOrHod && <section className="rounded-xl border border-slate-200 bg-white shadow-sm"><div className="border-b border-slate-200 px-5 py-4"><h2 className="flex items-center gap-2 font-semibold"><Users className="h-4 w-4 text-indigo-600" /> Registered campus accounts ({users.length})</h2></div><div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="bg-slate-50 text-xs uppercase text-slate-500"><tr><th className="px-5 py-3">Name</th><th className="px-5 py-3">Email</th><th className="px-5 py-3">Role</th><th className="px-5 py-3">Status</th></tr></thead><tbody className="divide-y divide-slate-100">{users.map((account) => <tr key={account.id}><td className="px-5 py-3 font-medium">{account.full_name}</td><td className="px-5 py-3 text-slate-600">{account.email}</td><td className="px-5 py-3">{user?.role === "admin" ? <select value={account.role} disabled={busy || account.id === user.id} onChange={(event) => void run(() => apiRequest(`/users/${account.id}/role`, { method: "PATCH", body: JSON.stringify({ role: event.target.value }) }))} className="rounded border border-slate-200 bg-white px-1 py-0.5 text-xs text-indigo-700"><option value="student">Student</option><option value="moderator">Moderator</option><option value="faculty">Faculty</option><option value="hod">HOD</option><option value="admin">Admin</option></select> : <span className="uppercase text-xs text-indigo-700">{account.role}</span>}</td><td className="px-5 py-3"><button disabled={busy || account.id === user?.id || (account.role === "admin" && user?.role !== "admin")} onClick={() => void run(() => apiRequest(`/users/${account.id}/status`, { method: "PATCH", body: JSON.stringify({ is_active: !account.is_active }) }))} className={account.is_active ? "rounded-full bg-emerald-50 px-2 py-1 text-xs text-emerald-700" : "rounded-full bg-slate-100 px-2 py-1 text-xs text-slate-600"}>{account.is_active ? "Active" : "Inactive"}</button></td></tr>)}</tbody></table></div></section>}
  </div>;
}
