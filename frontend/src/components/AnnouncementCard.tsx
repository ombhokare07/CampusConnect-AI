import { Link } from "react-router-dom";
import {
  Bookmark,
  Calendar,
  CheckCircle2,
  ExternalLink,
  Layers,
  Pin,
  AlertCircle,
} from "lucide-react";
import { useAnnouncements } from "@/contexts/AnnouncementsContext";
import {
  cn,
  formatDateIST,
  getDeadlineCountdown,
  getPriorityBadgeClasses,
  getVerificationBadgeClasses,
} from "@/lib/utils";
import type { Announcement } from "@/types";

export function AnnouncementCard({ announcement }: { announcement: Announcement }) {
  const { savedItems, toggleSave, applications } = useAnnouncements();
  const isSaved = Boolean(savedItems[announcement.id]);
  const appTracking = applications[announcement.id];
  const countdown = getDeadlineCountdown(announcement.deadline);

  return (
    <div className="bg-white rounded-xl border border-slate-200 shadow-sm hover:shadow-md transition-shadow p-5 flex flex-col justify-between gap-4">
      <div>
        {/* Top badges */}
        <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-slate-900 text-white">
              {announcement.category}
            </span>
            <span
              className={cn(
                "px-2.5 py-0.5 rounded-full text-xs font-medium border",
                getPriorityBadgeClasses(announcement.priority)
              )}
            >
              {announcement.priority}
            </span>
            {announcement.is_pinned && (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-purple-50 text-purple-700 border border-purple-200">
                <Pin className="h-3 w-3" /> Pinned
              </span>
            )}
          </div>

          <button
            onClick={() => toggleSave(announcement.id)}
            aria-label={isSaved ? "Remove bookmark" : "Bookmark announcement"}
            className={cn(
              "p-1.5 rounded-lg border transition-colors",
              isSaved
                ? "bg-indigo-50 border-indigo-200 text-indigo-600"
                : "border-slate-200 text-slate-400 hover:text-slate-700 hover:bg-slate-50"
            )}
          >
            <Bookmark className={cn("h-4 w-4", isSaved && "fill-current")} />
          </button>
        </div>

        {/* Title & Summary */}
        <Link
          to={`/announcements/${announcement.id}`}
          className="block group"
        >
          <h3 className="text-base font-semibold text-slate-900 group-hover:text-indigo-600 transition-colors line-clamp-2">
            {announcement.title}
          </h3>
        </Link>
        <p className="mt-2 text-sm text-slate-600 line-clamp-3 leading-relaxed">
          {announcement.summary}
        </p>

        {/* Source lineage */}
        <div className="mt-3 flex flex-wrap items-center gap-1.5">
          <span className="inline-flex items-center gap-1 text-xs text-slate-500">
            <Layers className="h-3.5 w-3.5 text-slate-400" />
            {announcement.source_count > 1
              ? `${announcement.source_count} groups:`
              : "Source:"}
          </span>
          {announcement.source_names.slice(0, 2).map((src) => (
            <span
              key={src}
              className="px-2 py-0.5 rounded bg-slate-100 text-slate-700 text-[11px] font-medium"
            >
              {src}
            </span>
          ))}
          {announcement.source_names.length > 2 && (
            <span className="text-[11px] text-slate-500">
              +{announcement.source_names.length - 2} more
            </span>
          )}
        </div>
      </div>

      {/* Footer */}
      <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2 text-xs">
        <div className="flex items-center gap-3">
          {announcement.deadline && (
            <span
              className={cn(
                "inline-flex items-center gap-1 font-medium",
                countdown.expired
                  ? "text-slate-400"
                  : countdown.urgent
                  ? "text-rose-600"
                  : "text-slate-600"
              )}
            >
              <Calendar className="h-3.5 w-3.5" />
              {formatDateIST(announcement.deadline)} ({countdown.label})
            </span>
          )}
        </div>

        <div className="flex items-center gap-2">
          <span
            className={cn(
              "inline-flex items-center gap-1 px-2 py-0.5 rounded-full border text-[11px] font-medium",
              getVerificationBadgeClasses(announcement.verification_status)
            )}
          >
            {announcement.verification_status === "verified" ? (
              <CheckCircle2 className="h-3 w-3" />
            ) : (
              <AlertCircle className="h-3 w-3" />
            )}
            {Math.round(announcement.confidence_score * 100)}% AI
          </span>

          {appTracking && (
            <span className="px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700 border border-indigo-200 text-[11px] font-medium capitalize">
              {appTracking.status.replace("_", " ")}
            </span>
          )}

          <Link
            to={`/announcements/${announcement.id}`}
            className="inline-flex items-center gap-1 font-semibold text-indigo-600 hover:text-indigo-700"
          >
            Details <ExternalLink className="h-3 w-3" />
          </Link>
        </div>
      </div>
    </div>
  );
}
