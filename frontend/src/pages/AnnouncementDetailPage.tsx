import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  Bookmark,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  ExternalLink,
  Layers,
  Mail,
  Share2,
  Sparkles,
  User as UserIcon,
} from "lucide-react";
import { useAnnouncements } from "@/contexts/AnnouncementsContext";
import {
  cn,
  formatDateIST,
  getPriorityBadgeClasses,
  getVerificationBadgeClasses,
} from "@/lib/utils";
import type { ApplicationStatus } from "@/types";
import type { Announcement } from "@/types";
import { ApiError, apiRequest } from "@/lib/api";

const APP_STATUSES: { value: ApplicationStatus; label: string }[] = [
  { value: "interested", label: "Interested" },
  { value: "applied", label: "Applied" },
  { value: "interview_scheduled", label: "Interview Scheduled" },
  { value: "offered", label: "Offered" },
  { value: "rejected", label: "Rejected" },
];

export function AnnouncementDetailPage() {
  const { id } = useParams<{ id: string }>();
  const {
    savedItems,
    toggleSave,
    updateSavedNote,
    applications,
    updateApplicationStatus,
  } = useAnnouncements();

  const [announcement, setAnnouncement] = useState<Announcement | null>(null);
  const [detailLoading, setDetailLoading] = useState(true);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);
  const [noteInput, setNoteInput] = useState(
    (id && savedItems[id]?.notes) || ""
  );

  useEffect(() => {
    if (!id) {
      setDetailLoading(false);
      setDetailError("Announcement not found.");
      return;
    }
    let cancelled = false;
    setDetailLoading(true);
    setDetailError(null);
    apiRequest<Announcement>(`/announcements/${id}`)
      .then((item) => {
        if (!cancelled) setAnnouncement(item);
      })
      .catch((error) => {
        if (!cancelled) {
          setAnnouncement(null);
          setDetailError(error instanceof ApiError ? error.message : "Announcement not found.");
        }
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [id]);

  useEffect(() => {
    setNoteInput((id && savedItems[id]?.notes) || "");
  }, [id, savedItems]);

  if (detailLoading) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-10 text-center">
        <p className="text-slate-500 text-sm">Loading announcement…</p>
      </div>
    );
  }

  if (!announcement) {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-10 text-center space-y-3">
        <p className="text-slate-700 font-medium">{detailError || "Announcement not found."}</p>
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-indigo-600 font-medium">
          <ArrowLeft className="h-4 w-4" /> Back to Dashboard
        </Link>
      </div>
    );
  }

  const isSaved = Boolean(savedItems[announcement.id]);
  const currentTracking = applications[announcement.id];

  const handleShare = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Dashboard
        </Link>

        <div className="flex items-center gap-2">
          <button
            onClick={handleShare}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-200 bg-white text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            {copied ? <Check className="h-4 w-4 text-emerald-600" /> : <Share2 className="h-4 w-4" />}
            {copied ? "Link Copied" : "Share"}
          </button>

          <button
            onClick={() => toggleSave(announcement.id)}
            className={cn(
              "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border text-sm font-medium",
              isSaved
                ? "bg-indigo-50 border-indigo-200 text-indigo-700"
                : "bg-white border-slate-200 text-slate-700 hover:bg-slate-50"
            )}
          >
            <Bookmark className={cn("h-4 w-4", isSaved && "fill-current")} />
            {isSaved ? "Saved" : "Bookmark"}
          </button>
        </div>
      </div>

      {/* Header Card */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="px-3 py-1 rounded-full text-xs font-semibold bg-slate-900 text-white">
            {announcement.category}
          </span>
          <span
            className={cn(
              "px-3 py-1 rounded-full text-xs font-medium border",
              getPriorityBadgeClasses(announcement.priority)
            )}
          >
            {announcement.priority} Priority
          </span>
          <span
            className={cn(
              "inline-flex items-center gap-1 px-3 py-1 rounded-full text-xs font-medium border",
              getVerificationBadgeClasses(announcement.verification_status)
            )}
          >
            <CheckCircle2 className="h-3.5 w-3.5" />
            {announcement.verification_status.replace("_", " ")} ({Math.round(announcement.confidence_score * 100)}% AI confidence)
          </span>
        </div>

        <h1 className="text-2xl font-bold text-slate-900">{announcement.title}</h1>

        {/* AI Summary */}
        <div className="bg-indigo-50/70 border border-indigo-100 rounded-lg p-4">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-indigo-700 uppercase tracking-wider mb-1">
            <Sparkles className="h-3.5 w-3.5" /> AI Summary
          </div>
          <p className="text-sm text-slate-800 leading-relaxed">{announcement.summary}</p>
        </div>

        {/* Key Metadata Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 pt-2 text-sm">
          <div className="flex items-start gap-2.5">
            <Calendar className="h-4 w-4 text-rose-500 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs text-slate-500">Deadline</p>
              <p className="font-medium text-slate-900">
                {formatDateIST(announcement.deadline, true)}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <Clock className="h-4 w-4 text-indigo-500 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs text-slate-500">First Detected</p>
              <p className="font-medium text-slate-900">
                {formatDateIST(announcement.first_detected_at, true)}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <UserIcon className="h-4 w-4 text-slate-500 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs text-slate-500">Sender</p>
              <p className="font-medium text-slate-900">
                {announcement.sender || "Not exposed by notification"}
              </p>
            </div>
          </div>

          <div className="flex items-start gap-2.5">
            <Mail className="h-4 w-4 text-slate-500 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs text-slate-500">Contact</p>
              <p className="font-medium text-slate-900">
                {announcement.contact_info || "Not specified"}
              </p>
            </div>
          </div>
        </div>

        {announcement.application_url && (
          <div className="pt-2">
            <a
              href={announcement.application_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold"
            >
              Open Application / Registration Link
              <ExternalLink className="h-4 w-4" />
            </a>
          </div>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left 2 cols: Extracted Fields + Original Message */}
        <div className="lg:col-span-2 space-y-6">
          {Object.keys(announcement.extracted_data || {}).length > 0 && (
            <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
              <h2 className="text-base font-semibold text-slate-900 mb-4">
                Structured Extracted Information
              </h2>
              <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                {Object.entries(announcement.extracted_data).map(([key, value]) => (
                  <div key={key} className="bg-slate-50 rounded-lg p-3 border border-slate-100">
                    <dt className="text-xs font-medium text-slate-500">{key}</dt>
                    <dd className="mt-1 text-sm font-semibold text-slate-900">
                      {Array.isArray(value) ? value.join(", ") : value || "Not specified"}
                    </dd>
                  </div>
                ))}
              </dl>
            </div>
          )}

          <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
            <h2 className="text-base font-semibold text-slate-900 mb-3">
              Preserved Original Message
            </h2>
            <pre className="whitespace-pre-wrap font-sans text-sm text-slate-700 bg-slate-50 border border-slate-200 rounded-lg p-4 leading-relaxed">
              {announcement.full_content}
            </pre>
          </div>
        </div>

        {/* Right col: Source Lineage, Application Tracking, Personal Notes */}
        <div className="space-y-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-semibold text-slate-900 flex items-center gap-2">
              <Layers className="h-4 w-4 text-indigo-600" />
              Source Lineage ({announcement.source_count} group{announcement.source_count === 1 ? "" : "s"})
            </h2>
            <div className="flex flex-wrap gap-2">
              {announcement.source_names.map((src) => (
                <span
                  key={src}
                  className="px-2.5 py-1 rounded-md bg-slate-100 text-slate-800 text-xs font-medium"
                >
                  {src}
                </span>
              ))}
            </div>
            <p className="text-xs text-slate-500">
              Latest detected: {formatDateIST(announcement.last_detected_at, true)}
            </p>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Application Status Tracker</h2>
            <select
              value={currentTracking?.status || ""}
              onChange={(e) => {
                if (e.target.value) {
                  updateApplicationStatus(announcement.id, e.target.value as ApplicationStatus);
                }
              }}
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            >
              <option value="">Not tracked yet</option>
              {APP_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
            {currentTracking && (
              <p className="text-xs text-emerald-700 bg-emerald-50 border border-emerald-200 rounded-md px-2.5 py-1.5">
                Marked as <strong className="capitalize">{currentTracking.status.replace("_", " ")}</strong> on{" "}
                {formatDateIST(currentTracking.applied_date)}
              </p>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-semibold text-slate-900">Personal Notes</h2>
            <textarea
              rows={4}
              value={noteInput}
              onChange={(e) => setNoteInput(e.target.value)}
              placeholder="Add personal reminders, resume version, or referral notes..."
              className="w-full px-3 py-2 text-sm border border-slate-200 rounded-lg bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
            />
            <button
              onClick={() => updateSavedNote(announcement.id, noteInput)}
              className="w-full py-2 px-3 rounded-lg bg-slate-900 hover:bg-slate-800 text-white text-xs font-semibold"
            >
              Save Note
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
