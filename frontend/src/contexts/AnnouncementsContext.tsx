import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { apiRequest } from "@/lib/api";
import { SAMPLE_ANNOUNCEMENTS, SAMPLE_NOTIFICATIONS } from "@/lib/sampleData";
import { useAuth } from "@/contexts/AuthContext";
import type {
  Announcement,
  ApplicationStatus,
  ApplicationTrackingRecord,
  NotificationItem,
  SavedItemRecord,
} from "@/types";

interface AnnouncementsContextValue {
  announcements: Announcement[];
  isLoading: boolean;
  isPreviewMode: boolean;
  searchQuery: string;
  setSearchQuery: (q: string) => void;
  savedItems: Record<string, SavedItemRecord>;
  applications: Record<string, ApplicationTrackingRecord>;
  notifications: NotificationItem[];
  unreadCount: number;
  toggleSave: (announcementId: string) => void;
  updateSavedNote: (announcementId: string, notes: string) => void;
  updateApplicationStatus: (
    announcementId: string,
    status: ApplicationStatus,
    customNotes?: string
  ) => void;
  markNotificationRead: (id: string) => void;
  markAllNotificationsRead: () => void;
  refreshNotifications: () => Promise<void>;
  refreshAnnouncements: () => Promise<void>;
}

const AnnouncementsContext = createContext<AnnouncementsContextValue | undefined>(undefined);

const SAVED_STORAGE_KEY = "campusconnect_saved_items";
const APPS_STORAGE_KEY = "campusconnect_applications";

export function AnnouncementsProvider({ children }: { children: React.ReactNode }) {
  const { isAuthenticated, user } = useAuth();
  const [announcements, setAnnouncements] = useState<Announcement[]>(SAMPLE_ANNOUNCEMENTS);
  const [isLoading, setIsLoading] = useState(true);
  const [isPreviewMode, setIsPreviewMode] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");
  const [notifications, setNotifications] = useState<NotificationItem[]>(SAMPLE_NOTIFICATIONS);

  const [savedItems, setSavedItems] = useState<Record<string, SavedItemRecord>>(() => {
    try {
      const raw = localStorage.getItem(SAVED_STORAGE_KEY);
      return raw ? JSON.parse(raw) : {};
    } catch {
      return {};
    }
  });

  const [applications, setApplications] = useState<Record<string, ApplicationTrackingRecord>>(
    () => {
      try {
        const raw = localStorage.getItem(APPS_STORAGE_KEY);
        return raw ? JSON.parse(raw) : {};
      } catch {
        return {};
      }
    }
  );
  const accountGeneration = useRef(0);

  useEffect(() => {
    accountGeneration.current += 1;
  }, [user?.id]);

  useEffect(() => {
    if (!isAuthenticated) {
      setSavedItems({});
      setApplications({});
      setNotifications(SAMPLE_NOTIFICATIONS);
      localStorage.removeItem(SAVED_STORAGE_KEY);
      localStorage.removeItem(APPS_STORAGE_KEY);
    }
  }, [isAuthenticated]);

  useEffect(() => {
    localStorage.setItem(SAVED_STORAGE_KEY, JSON.stringify(savedItems));
  }, [savedItems]);

  useEffect(() => {
    localStorage.setItem(APPS_STORAGE_KEY, JSON.stringify(applications));
  }, [applications]);

  const refreshAnnouncements = useCallback(async () => {
    const generation = accountGeneration.current;
    setIsLoading(true);
    try {
      const activeRes = await apiRequest<{ items: Announcement[] }>("/announcements?page_size=100");
      if (generation !== accountGeneration.current) return;
      let nextAnnouncements = activeRes?.items || [];
      if (user && ["moderator", "faculty", "hod", "admin"].includes(user.role)) {
        const archivedRes = await apiRequest<{ items: Announcement[] }>(
          "/announcements?archived=true&page_size=100&include_expired=true"
        );
        if (generation !== accountGeneration.current) return;
        const combined = new Map<string, Announcement>();
        nextAnnouncements.forEach((item) => combined.set(item.id, item));
        (archivedRes?.items || []).forEach((item) => combined.set(item.id, item));
        nextAnnouncements = Array.from(combined.values());
      }
      if (Array.isArray(nextAnnouncements)) {
        setAnnouncements(nextAnnouncements);
        setIsPreviewMode(false);
      }
    } catch {
      // Backend /announcements endpoint arrives in Phase 4/9; fall back cleanly to preview dataset
      setAnnouncements(SAMPLE_ANNOUNCEMENTS);
      setIsPreviewMode(true);
    } finally {
      setIsLoading(false);
    }
  }, [user?.role]);

  useEffect(() => {
    void refreshAnnouncements();
  }, [refreshAnnouncements, user?.id]);

  useEffect(() => {
    if (!isAuthenticated) return;
    const interval = setInterval(() => {
      void refreshAnnouncements();
    }, 5 * 60 * 1000);
    const onFocus = () => {
      void refreshAnnouncements();
    };
    window.addEventListener("focus", onFocus);
    return () => {
      clearInterval(interval);
      window.removeEventListener("focus", onFocus);
    };
  }, [isAuthenticated, refreshAnnouncements]);

  const refreshNotifications = useCallback(async () => {
    if (!isAuthenticated) {
      setNotifications(SAMPLE_NOTIFICATIONS);
      return;
    }
    try {
      setNotifications(await apiRequest<NotificationItem[]>("/notifications"));
    } catch {
      // Keep any existing inbox visible while a transient API error is resolved.
    }
  }, [isAuthenticated]);

  useEffect(() => {
    void refreshNotifications();
  }, [refreshNotifications]);

  const refreshPersonalization = useCallback(async () => {
    if (!isAuthenticated || !user) {
      setSavedItems({});
      setApplications({});
      setNotifications(SAMPLE_NOTIFICATIONS);
      return;
    }
    const generation = accountGeneration.current;
    try {
      const [saved, tracked] = await Promise.all([
        apiRequest<Array<{ announcement_id: string; notes: string | null; created_at: string }>>("/users/me/saved"),
        apiRequest<Array<{ announcement_id: string; status: ApplicationStatus; applied_date: string; custom_notes: string | null }>>("/users/me/applications"),
      ]);
      if (generation !== accountGeneration.current) return;
      setSavedItems(Object.fromEntries(saved.map((item) => [item.announcement_id, {
        announcement_id: item.announcement_id,
        notes: item.notes || "",
        saved_at: item.created_at,
      }])));
      setApplications(Object.fromEntries(tracked.map((item) => [item.announcement_id, {
        announcement_id: item.announcement_id,
        status: item.status,
        applied_date: item.applied_date,
        custom_notes: item.custom_notes || "",
      }])));
    } catch {
      // Browser storage remains an offline fallback; it synchronizes after the
      // next successful authenticated refresh.
    }
  }, [isAuthenticated, user?.id]);

  useEffect(() => {
    void refreshPersonalization();
  }, [refreshPersonalization]);

  const toggleSave = (announcementId: string) => {
    const wasSaved = Boolean(savedItems[announcementId]);
    setSavedItems((prev) => {
      const next = { ...prev };
      if (next[announcementId]) {
        delete next[announcementId];
      } else {
        next[announcementId] = {
          announcement_id: announcementId,
          notes: "",
          saved_at: new Date().toISOString(),
        };
      }
      return next;
    });
    if (isAuthenticated) {
      const request = wasSaved
        ? apiRequest<void>(`/users/me/saved/${announcementId}`, { method: "DELETE" })
        : apiRequest(`/users/me/saved`, {
            method: "POST",
            body: JSON.stringify({ announcement_id: announcementId, notes: "" }),
          });
      void request.catch(() => void refreshPersonalization());
    }
  };

  const updateSavedNote = (announcementId: string, notes: string) => {
    const existing = savedItems[announcementId];
    setSavedItems((prev) => ({
      ...prev,
      [announcementId]: {
        announcement_id: announcementId,
        notes,
        saved_at: prev[announcementId]?.saved_at || new Date().toISOString(),
      },
    }));
    if (isAuthenticated) {
      const request = existing
        ? apiRequest(`/users/me/saved/${announcementId}`, {
            method: "PATCH",
            body: JSON.stringify({ announcement_id: announcementId, notes }),
          })
        : apiRequest(`/users/me/saved`, {
            method: "POST",
            body: JSON.stringify({ announcement_id: announcementId, notes }),
          });
      void request.catch(() => void refreshPersonalization());
    }
  };

  const updateApplicationStatus = (
    announcementId: string,
    status: ApplicationStatus,
    customNotes?: string
  ) => {
    setApplications((prev) => ({
      ...prev,
      [announcementId]: {
        announcement_id: announcementId,
        status,
        applied_date: prev[announcementId]?.applied_date || new Date().toISOString(),
        custom_notes: customNotes ?? prev[announcementId]?.custom_notes ?? "",
      },
    }));
    if (isAuthenticated) {
      void apiRequest(`/users/me/applications/${announcementId}`, {
        method: "PUT",
        body: JSON.stringify({ status, custom_notes: customNotes }),
      }).catch(() => void refreshPersonalization());
    }
  };

  const markNotificationRead = (id: string) => {
    setNotifications((prev) =>
      prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
    );
    if (isAuthenticated) {
      void apiRequest<NotificationItem>(`/notifications/${id}/read`, { method: "PATCH" })
        .catch(() => void refreshNotifications());
    }
  };

  const markAllNotificationsRead = () => {
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    if (isAuthenticated) {
      void apiRequest<void>("/notifications/read-all", { method: "POST" })
        .catch(() => void refreshNotifications());
    }
  };

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  return (
    <AnnouncementsContext.Provider
      value={{
        announcements,
        isLoading,
        isPreviewMode,
        searchQuery,
        setSearchQuery,
        savedItems,
        applications,
        notifications,
        unreadCount,
        toggleSave,
        updateSavedNote,
        updateApplicationStatus,
        markNotificationRead,
        markAllNotificationsRead,
        refreshNotifications,
        refreshAnnouncements,
      }}
    >
      {children}
    </AnnouncementsContext.Provider>
  );
}

export function useAnnouncements() {
  const ctx = useContext(AnnouncementsContext);
  if (!ctx) {
    throw new Error("useAnnouncements must be used within an AnnouncementsProvider");
  }
  return ctx;
}
