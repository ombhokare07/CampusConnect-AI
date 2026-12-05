import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck, SlidersHorizontal } from "lucide-react";
import { useAnnouncements } from "@/contexts/AnnouncementsContext";
import { useAuth } from "@/contexts/AuthContext";
import { apiRequest } from "@/lib/api";
import { cn, formatDateIST } from "@/lib/utils";

type Preferences = { internship_alerts: boolean; hackathon_alerts: boolean; workshop_alerts: boolean; academic_alerts: boolean; deadline_reminders: boolean };

export function NotificationsPage() {
  const { notifications, markNotificationRead, markAllNotificationsRead } = useAnnouncements();
  const { isAuthenticated } = useAuth();
  const [preferences, setPreferences] = useState<Preferences | null>(null);

  useEffect(() => {
    if (!isAuthenticated) return;
    void apiRequest<Preferences>("/notifications/preferences/me").then(setPreferences).catch(() => undefined);
  }, [isAuthenticated]);

  const setPreference = (field: keyof Preferences, value: boolean) => {
    if (!preferences) return;
    const next = { ...preferences, [field]: value };
    setPreferences(next);
    void apiRequest<Preferences>("/notifications/preferences/me", { method: "PUT", body: JSON.stringify({ [field]: value }) })
      .then(setPreferences)
      .catch(() => setPreferences(preferences));
  };

  return (
    <div className="space-y-6 max-w-3xl">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-500">
            New opportunities, deadline reminders, and critical academic alerts.
          </p>
        </div>

        <button
          onClick={markAllNotificationsRead}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 bg-white text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <CheckCheck className="h-4 w-4 text-indigo-600" />
          Mark all read
        </button>
      </div>

      {preferences && (
        <section className="rounded-xl border border-slate-200 bg-white p-4">
          <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-slate-900"><SlidersHorizontal className="h-4 w-4 text-indigo-600" /> Alert preferences</div>
          <div className="grid gap-2 sm:grid-cols-2">
            {([ ["internship_alerts", "Internships, placements & scholarships"], ["hackathon_alerts", "Hackathons & competitions"], ["workshop_alerts", "Workshops & events"], ["academic_alerts", "Important academic notices"], ["deadline_reminders", "Deadline reminders"] ] as [keyof Preferences, string][]).map(([field, label]) => (
              <label key={field} className="flex items-center justify-between gap-3 rounded-lg bg-slate-50 px-3 py-2 text-sm text-slate-700"><span>{label}</span><input type="checkbox" checked={preferences[field]} onChange={(event) => setPreference(field, event.target.checked)} /></label>
            ))}
          </div>
        </section>
      )}

      <div className="space-y-3">
        {notifications.map((n) => (
          <div
            key={n.id}
            onClick={() => markNotificationRead(n.id)}
            className={cn(
              "rounded-xl border p-4 transition-colors cursor-pointer flex items-start gap-3",
              n.is_read
                ? "bg-white border-slate-200"
                : "bg-indigo-50/50 border-indigo-200 shadow-sm"
            )}
          >
            <div
              className={cn(
                "p-2 rounded-lg shrink-0 mt-0.5",
                n.is_read ? "bg-slate-100 text-slate-500" : "bg-indigo-600 text-white"
              )}
            >
              <Bell className="h-4 w-4" />
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-semibold text-slate-900">{n.title}</p>
                <span className="text-xs text-slate-400 shrink-0">
                  {formatDateIST(n.created_at, true)}
                </span>
              </div>
              <p className="text-sm text-slate-600 mt-1">{n.message}</p>
              {n.announcement_id && (
                <Link
                  to={`/announcements/${n.announcement_id}`}
                  className="inline-block mt-2 text-xs font-semibold text-indigo-600 hover:text-indigo-700"
                >
                  View announcement →
                </Link>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
