export interface StatusResponse {
  version: string;
  connected: boolean;
  ig_user_id: string;
  ig_username: string;
  account_type: string;
  followers_count: number | null;
  follows_count: number | null;
  media_count: number | null;
  profile_picture_url: string;
  token_expires_at: string;
  token_days_remaining: number | null;
  public_base_url: string;
  webhook_url: string;
  oauth_redirect_uri: string;
  ha_events_enabled: boolean;
  counts: {
    unread_dms: number;
    unread_comments: number;
    pending_drafts: number;
    total_dms: number;
    total_comments: number;
  };
}

export interface SettingsResponse {
  meta_app_id: string;
  meta_app_secret_configured: boolean;
  webhook_verify_token: string;
  public_base_url: string;
  access_token_configured: boolean;
  ig_user_id: string;
  ig_username: string;
  token_expires_at: string;
}

export interface DraftItem {
  id: number;
  kind: "dm" | "comment_reply" | "post";
  target_id: string;
  target_label: string;
  text: string;
  media_url: string;
  media_type: "IMAGE" | "REELS" | "STORIES";
  source: string;
  status: "pending" | "sent" | "rejected" | "failed";
  external_result_id: string;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface DMItem {
  id: number;
  external_id: string;
  sender_id: string;
  sender_username: string;
  recipient_id: string;
  direction: "inbound" | "outbound";
  text: string;
  media_url: string;
  status: string;
  created_at: string;
}

export interface CommentItem {
  id: number;
  external_id: string;
  media_id: string;
  author_username: string;
  kind: "comment" | "mention";
  text: string;
  status: string;
  created_at: string;
}

export interface ActivityLog {
  id: number;
  level: string;
  category: string;
  message: string;
  created_at: string;
}

async function req<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export const api = {
  getStatus: () => req<StatusResponse>("api/status"),
  getSettings: () => req<SettingsResponse>("api/settings"),
  saveSettings: (body: Record<string, string>) =>
    req<SettingsResponse>("api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  getOAuthUrl: () => req<{ url: string; redirect_uri: string }>("api/oauth/url"),
  refreshToken: () => req<Record<string, unknown>>("api/oauth/refresh", { method: "POST" }),
  syncProfile: () => req<Record<string, unknown>>("api/profile/sync", { method: "POST" }),
  listDrafts: () => req<{ items: DraftItem[] }>("api/drafts?limit=100"),
  createDraft: (body: Record<string, unknown>) =>
    req<DraftItem>("api/drafts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  patchDraft: (id: number, body: Record<string, unknown>) =>
    req<DraftItem>(`api/drafts/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  approveDraft: (id: number) => req<DraftItem>(`api/drafts/${id}/approve`, { method: "POST" }),
  rejectDraft: (id: number) => req<DraftItem>(`api/drafts/${id}/reject`, { method: "POST" }),
  deleteDraft: (id: number) => req<{ deleted: boolean }>(`api/drafts/${id}`, { method: "DELETE" }),
  listDMs: () => req<{ items: DMItem[] }>("api/dms?limit=100"),
  markDM: (id: number, status: string) =>
    req<DMItem>(`api/dms/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),
  listComments: () => req<{ items: CommentItem[] }>("api/comments?limit=100"),
  markComment: (id: number, status: string) =>
    req<CommentItem>(`api/comments/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),
  uploadMedia: async (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ public_url: string; relative_url: string; filename: string }>("api/media/upload", {
      method: "POST",
      body: fd,
    });
  },
  publishDirect: (body: { media_url: string; caption: string; media_type: string }) =>
    req<DraftItem>("api/publish", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  getLogs: () => req<{ items: ActivityLog[] }>("api/logs?limit=100"),
};
