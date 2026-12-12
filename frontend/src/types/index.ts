export type UserRole = "student" | "moderator" | "faculty" | "hod" | "admin";

export interface User {
  id: string;
  email: string;
  full_name: string;
  department: string | null;
  academic_year: string | null;
  role: UserRole;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export type AnnouncementCategory =
  | "Internship"
  | "Placement"
  | "Hackathon"
  | "Competition"
  | "Workshop"
  | "Seminar"
  | "Technical Event"
  | "Cultural Activity"
  | "Sports"
  | "Academic Notice"
  | "Examination"
  | "Assignment"
  | "Scholarship"
  | "General Announcement"
  | "Other";

export type AnnouncementPriority = "Critical" | "High" | "Medium" | "Low";

export type VerificationStatus = "verified" | "pending_review" | "flagged";

export type ApplicationStatus =
  | "interested"
  | "applied"
  | "interview_scheduled"
  | "offered"
  | "rejected";

export interface AnnouncementSourceDetail {
  source_name: string;
  source_type: string;
  sender: string | null;
  received_at: string;
}

export interface Announcement {
  id: string;
  title: string;
  category: AnnouncementCategory;
  summary: string;
  full_content: string;
  priority: AnnouncementPriority;
  deadline: string | null;
  event_date: string | null;
  application_url: string | null;
  contact_info: string | null;
  extracted_data: Record<string, string | string[] | null>;
  confidence_score: number;
  verification_status: VerificationStatus;
  is_pinned: boolean;
  is_archived: boolean;
  first_detected_at: string;
  last_detected_at: string;
  created_at: string;
  updated_at: string;
  source_count: number;
  source_names: string[];
  expires_at: string | null;
  sender?: string | null;
  sources_detail?: AnnouncementSourceDetail[];
}

export interface NotificationItem {
  id: string;
  announcement_id: string | null;
  title: string;
  message: string;
  is_read: boolean;
  notification_type: "new_opportunity" | "deadline_reminder" | "important_notice";
  created_at: string;
}

export interface SavedItemRecord {
  announcement_id: string;
  notes: string;
  saved_at: string;
}

export interface ApplicationTrackingRecord {
  announcement_id: string;
  status: ApplicationStatus;
  applied_date: string;
  custom_notes: string;
}
