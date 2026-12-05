import { useMemo, useState } from "react";
import {
  Briefcase,
  CalendarClock,
  CalendarDays,
  FileWarning,
  Layers,
  Megaphone,
  Sparkles,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AnnouncementCard } from "@/components/AnnouncementCard";
import { useAnnouncements } from "@/contexts/AnnouncementsContext";

export function DashboardPage() {
  const { announcements, searchQuery } = useAnnouncements();
  const [selectedCategory, setSelectedCategory] = useState<string>("all");
  const [selectedPriority, setSelectedPriority] = useState<string>("all");
  const [selectedSource, setSelectedSource] = useState<string>("all");
  const [selectedStatus, setSelectedStatus] = useState<string>("all");

  const activeAnnouncements = useMemo(
    () => announcements.filter((a) => !a.is_archived),
    [announcements]
  );

  const uniqueSources = useMemo(() => {
    const set = new Set<string>();
    activeAnnouncements.forEach((a) => a.source_names.forEach((s) => set.add(s)));
    return Array.from(set).sort();
  }, [activeAnnouncements]);

  const uniqueCategories = useMemo(() => {
    const set = new Set<string>();
    activeAnnouncements.forEach((a) => set.add(a.category));
    return Array.from(set).sort();
  }, [activeAnnouncements]);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return activeAnnouncements.filter((a) => {
      if (selectedCategory !== "all" && a.category !== selectedCategory) return false;
      if (selectedPriority !== "all" && a.priority !== selectedPriority) return false;
      if (selectedSource !== "all" && !a.source_names.includes(selectedSource)) return false;
      if (selectedStatus !== "all" && a.verification_status !== selectedStatus) return false;
      if (q) {
        const haystack = [
          a.title,
          a.summary,
          a.full_content,
          a.category,
          ...a.source_names,
          a.sender || "",
        ]
          .join(" ")
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [
    activeAnnouncements,
    searchQuery,
    selectedCategory,
    selectedPriority,
    selectedSource,
    selectedStatus,
  ]);

  const metrics = useMemo(() => {
    const now = Date.now();
    const sevenDaysMs = 7 * 24 * 60 * 60 * 1000;
    const oneDayMs = 24 * 60 * 60 * 1000;

    return {
      total: activeAnnouncements.length,
      newRecent: activeAnnouncements.filter(
        (a) => now - new Date(a.created_at).getTime() <= 3 * oneDayMs
      ).length,
      internships: activeAnnouncements.filter((a) => a.category === "Internship").length,
      upcomingDeadlines: activeAnnouncements.filter((a) => {
        if (!a.deadline) return false;
        const diff = new Date(a.deadline).getTime() - now;
        return diff > 0 && diff <= sevenDaysMs * 3;
      }).length,
      upcomingEvents: activeAnnouncements.filter((a) => Boolean(a.event_date)).length,
      importantNotices: activeAnnouncements.filter(
        (a) => a.priority === "Critical" || a.is_pinned
      ).length,
    };
  }, [activeAnnouncements]);

  const categoryChartData = useMemo(() => {
    const counts: Record<string, number> = {};
    activeAnnouncements.forEach((a) => {
      counts[a.category] = (counts[a.category] || 0) + 1;
    });
    return Object.entries(counts)
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count);
  }, [activeAnnouncements]);

  const sourceChartData = useMemo(() => {
    const counts: Record<string, number> = {};
    activeAnnouncements.forEach((a) => {
      a.source_names.forEach((s) => {
        counts[s] = (counts[s] || 0) + 1;
      });
    });
    return Object.entries(counts)
      .map(([source, messages]) => ({ source, messages }))
      .sort((a, b) => b.messages - a.messages)
      .slice(0, 6);
  }, [activeAnnouncements]);

  const trendChartData = useMemo(() => {
    const days: Record<string, number> = {};
    activeAnnouncements.forEach((a) => {
      const label = new Date(a.created_at).toLocaleDateString("en-IN", {
        day: "2-digit",
        month: "short",
      });
      days[label] = (days[label] || 0) + 1;
    });
    return Object.entries(days).map(([date, announcementsCount]) => ({
      date,
      announcements: announcementsCount,
    }));
  }, [activeAnnouncements]);

  const statCards = [
    { label: "Total Announcements", value: metrics.total, icon: Megaphone, accent: "text-indigo-600 bg-indigo-50" },
    { label: "New Announcements", value: metrics.newRecent, icon: Sparkles, accent: "text-purple-600 bg-purple-50" },
    { label: "Active Internships", value: metrics.internships, icon: Briefcase, accent: "text-blue-600 bg-blue-50" },
    { label: "Upcoming Deadlines", value: metrics.upcomingDeadlines, icon: CalendarClock, accent: "text-rose-600 bg-rose-50" },
    { label: "Upcoming Events", value: metrics.upcomingEvents, icon: CalendarDays, accent: "text-emerald-600 bg-emerald-50" },
    { label: "Important Notices", value: metrics.importantNotices, icon: FileWarning, accent: "text-amber-600 bg-amber-50" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Campus Intelligence Dashboard</h1>
          <p className="text-sm text-slate-500">
            Centralized, AI-categorized opportunities and notices from authorized college groups.
          </p>
        </div>
      </div>

      {/* KPI Metric Cards */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <div
              key={card.label}
              className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-col justify-between gap-3"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-medium text-slate-500">{card.label}</span>
                <span className={`p-2 rounded-lg ${card.accent}`}>
                  <Icon className="h-4 w-4" />
                </span>
              </div>
              <p className="text-2xl font-bold text-slate-900">{card.value}</p>
            </div>
          );
        })}
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Category Distribution</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categoryChartData} layout="vertical" margin={{ left: 10, right: 16 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
                <YAxis dataKey="name" type="category" width={105} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#4f46e5" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900 mb-4">Announcement Trends</h2>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trendChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Area
                  type="monotone"
                  dataKey="announcements"
                  stroke="#7c3aed"
                  fill="#ede9fe"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Source Activity</h2>
            <Layers className="h-4 w-4 text-slate-400" />
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={sourceChartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="source" tick={{ fontSize: 10 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="messages" fill="#1e3a8a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-3">
        <select
          value={selectedCategory}
          onChange={(e) => setSelectedCategory(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="all">All Categories</option>
          {uniqueCategories.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <select
          value={selectedPriority}
          onChange={(e) => setSelectedPriority(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="all">All Priorities</option>
          <option value="Critical">Critical</option>
          <option value="High">High</option>
          <option value="Medium">Medium</option>
          <option value="Low">Low</option>
        </select>

        <select
          value={selectedSource}
          onChange={(e) => setSelectedSource(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="all">All Sources</option>
          {uniqueSources.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>

        <select
          value={selectedStatus}
          onChange={(e) => setSelectedStatus(e.target.value)}
          className="px-3 py-2 text-sm border border-slate-200 rounded-lg bg-slate-50 focus:outline-none focus:ring-2 focus:ring-indigo-500"
        >
          <option value="all">All Verification Statuses</option>
          <option value="verified">Verified</option>
          <option value="pending_review">Pending Review</option>
          <option value="flagged">Flagged</option>
        </select>

        {(selectedCategory !== "all" ||
          selectedPriority !== "all" ||
          selectedSource !== "all" ||
          selectedStatus !== "all") && (
          <button
            onClick={() => {
              setSelectedCategory("all");
              setSelectedPriority("all");
              setSelectedSource("all");
              setSelectedStatus("all");
            }}
            className="text-xs font-medium text-indigo-600 hover:text-indigo-700 ml-auto"
          >
            Reset Filters
          </button>
        )}
      </div>

      {/* Recent Announcements Feed */}
      <div>
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-lg font-semibold text-slate-900">
            Recent Announcements ({filtered.length})
          </h2>
        </div>

        {filtered.length === 0 ? (
          <div className="bg-white rounded-xl border border-slate-200 p-10 text-center text-slate-500 text-sm">
            No announcements match the selected filters or search query.
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {filtered.map((item) => (
              <AnnouncementCard key={item.id} announcement={item} />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
