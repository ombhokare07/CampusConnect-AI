import { useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import { AnnouncementCard } from "@/components/AnnouncementCard";
import { useAnnouncements } from "@/contexts/AnnouncementsContext";
import { CATEGORY_SLUG_MAP } from "@/lib/utils";

interface CategoryPageProps {
  mode?: "category" | "important" | "saved" | "archives";
}

export function CategoryPage({ mode = "category" }: CategoryPageProps) {
  const { slug } = useParams<{ slug: string }>();
  const { announcements, savedItems, searchQuery } = useAnnouncements();
  const [priorityFilter, setPriorityFilter] = useState<string>("all");

  const categoryName = slug ? CATEGORY_SLUG_MAP[slug] || slug : "";

  const pageTitle = useMemo(() => {
    if (mode === "important") return "Important & Pinned Announcements";
    if (mode === "saved") return "Saved Items & Bookmarks";
    if (mode === "archives") return "Archived Announcements";
    return categoryName || "Announcements";
  }, [mode, categoryName]);

  const items = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return announcements.filter((a) => {
      if (mode === "archives") {
        if (!a.is_archived) return false;
      } else {
        if (a.is_archived) return false;
      }

      if (mode === "important" && !a.is_pinned && a.priority !== "Critical") {
        return false;
      }
      if (mode === "saved" && !savedItems[a.id]) {
        return false;
      }
      if (mode === "category" && categoryName && a.category !== categoryName) {
        return false;
      }
      if (priorityFilter !== "all" && a.priority !== priorityFilter) {
        return false;
      }
      if (q) {
        const text = `${a.title} ${a.summary} ${a.full_content} ${a.source_names.join(" ")}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      return true;
    });
  }, [announcements, mode, categoryName, savedItems, priorityFilter, searchQuery]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">{pageTitle}</h1>
          <p className="text-sm text-slate-500">
            Showing {items.length} announcement{items.length === 1 ? "" : "s"}
          </p>
        </div>

        <select
          value={priorityFilter}
          onChange={(e) => setPriorityFilter(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-white focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="all">All Priorities</option>
          <option value="Critical">Critical</option>
          <option value="High">High</option>
          <option value="Medium">Medium</option>
          <option value="Low">Low</option>
        </select>
      </div>

      {items.length === 0 ? (
        <div className="bg-white rounded-xl border border-slate-200 p-12 text-center text-slate-500 text-sm">
          No announcements found in {pageTitle}.
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {items.map((item) => (
            <AnnouncementCard key={item.id} announcement={item} />
          ))}
        </div>
      )}
    </div>
  );
}
