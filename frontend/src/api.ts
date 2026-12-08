import type {
  AnalyticsSummary,
  BrandProfile,
  Campaign,
  ConfigStatus,
  DiscoveredFacebookPage,
  PostRecord,
  PublishWorkflowResponse,
  RunWorkflowResponse,
  SchedulerRunResponse,
  SocialAccount,
  User,
  VerifySocialResult,
} from "./types";

export const API_BASE = import.meta.env.VITE_API_URL || "/api";
const TOKEN_KEY = "social_ai_token";

export function getStoredToken(): string {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setStoredToken(token: string): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function resolveMediaUrl(rawPath?: string): string {
  if (!rawPath) return "";
  if (rawPath.startsWith("http://") || rawPath.startsWith("https://")) return rawPath;
  const clean = rawPath.startsWith("/") ? rawPath : `/${rawPath}`;
  if (clean.startsWith("/media/")) {
    return API_BASE.startsWith("http") ? `${API_BASE}${clean}` : clean;
  }
  return `${API_BASE}${clean}`;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (
    options.body &&
    !(options.body instanceof URLSearchParams) &&
    !(options.body instanceof FormData) &&
    !headers.has("Content-Type")
  ) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let message = `Erreur HTTP ${res.status}`;
    const rawText = await res.text();
    if (rawText) {
      try {
        const err = JSON.parse(rawText);
        if (typeof err?.detail === "string") {
          message = err.detail;
        } else if (Array.isArray(err?.detail) && err.detail[0]?.msg) {
          message = err.detail[0].msg;
        } else {
          message = rawText;
        }
      } catch {
        message = rawText.slice(0, 300);
      }
    }
    throw new Error(message);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export async function registerUser(payload: {
  company_name: string;
  full_name: string;
  email: string;
  password: string;
}): Promise<string> {
  const data = await request<{ access_token: string }>("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
  setStoredToken(data.access_token);
  return data.access_token;
}

export async function loginUser(email: string, password: string): Promise<string> {
  const body = new URLSearchParams({ username: email, password });
  const data = await request<{ access_token: string }>("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/x-www-form-urlencoded" },
    body,
  });
  setStoredToken(data.access_token);
  return data.access_token;
}

export function fetchMe(): Promise<User> {
  return request<User>("/auth/me");
}

export function fetchCampaigns(): Promise<Campaign[]> {
  return request<Campaign[]>("/campaigns");
}

export function createCampaign(name: string, goal: string): Promise<Campaign> {
  return request<Campaign>("/campaigns", {
    method: "POST",
    body: JSON.stringify({ name, goal }),
  });
}

export function fetchPosts(): Promise<PostRecord[]> {
  return request<PostRecord[]>("/posts");
}

export async function fetchBrandProfile(): Promise<BrandProfile | null> {
  try {
    const res = await request<{ data?: BrandProfile; sector?: string; audience?: string; tone?: string }>(
      "/brands/profile"
    );
    return {
      ...(res.data || {}),
      sector: res.data?.sector || res.sector,
      audience: res.data?.audience || res.audience,
      tone: res.data?.tone || res.tone,
    };
  } catch {
    return null;
  }
}

export function fetchConfigStatus(): Promise<ConfigStatus> {
  return request<ConfigStatus>("/workflows/config-status");
}

export function fetchAnalyticsSummary(): Promise<AnalyticsSummary> {
  return request<AnalyticsSummary>("/workflows/analytics/summary");
}

export function runCampaignWorkflow(
  campaignId: string,
  payload: {
    business_description: string;
    platform: "instagram" | "facebook";
    platforms?: Array<"instagram" | "facebook">;
    post_format: "image" | "carrousel" | "reel" | "video" | "story";
    image_provider: string;
    posts_per_week: number;
    weeks: number;
    start_date?: string;
    image_count?: number;
    carousel_count?: number;
    video_count?: number;
    demo_mode: boolean;
  }
): Promise<RunWorkflowResponse> {
  return request<RunWorkflowResponse>(`/workflows/campaigns/${campaignId}/run`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function editPost(
  postId: string,
  payload: {
    title?: string;
    caption?: string;
    cta?: string;
    hashtags?: string[];
    scheduled_at?: string | null;
  }
): Promise<PostRecord> {
  return request<PostRecord>(`/posts/${postId}`, {
    method: "PUT",
    body: JSON.stringify(payload),
  });
}

export function uploadPostMedia(postId: string, file: File): Promise<PostRecord> {
  const form = new FormData();
  form.append("file", file);
  return request<PostRecord>(`/posts/${postId}/media`, {
    method: "POST",
    body: form,
  });
}

export function submitDecision(
  postId: string,
  payload: {
    decision: "approve" | "revision" | "reject";
    comment: string;
    target?: "content" | "visual" | "both";
    schedule?: boolean;
    scheduled_at?: string | null;
  }
): Promise<PostRecord> {
  return request<PostRecord>(`/approvals/posts/${postId}/decide`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function publishPost(postId: string, targetPlatforms?: string[]): Promise<PublishWorkflowResponse> {
  return request<PublishWorkflowResponse>(`/workflows/posts/${postId}/publish`, {
    method: "POST",
    body: JSON.stringify({ target_platforms: targetPlatforms, execute_now: true }),
  });
}

export function runDueScheduler(): Promise<SchedulerRunResponse> {
  return request<SchedulerRunResponse>("/workflows/scheduler/run-due", {
    method: "POST",
  });
}

export function bulkApproveAndSchedule(
  campaignId: string,
  payload: { comment?: string; schedules?: Record<string, string> } = {}
): Promise<PostRecord[]> {
  return request<PostRecord[]>(`/approvals/campaigns/${campaignId}/approve-schedule-all`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchSocialAccounts(): Promise<SocialAccount[]> {
  return request<SocialAccount[]>("/social-accounts");
}

export function connectSocialAccount(payload: {
  platform: "instagram" | "facebook";
  account_name: string;
  external_id: string;
  access_token: string;
}): Promise<SocialAccount> {
  return request<SocialAccount>("/social-accounts", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteSocialAccount(accountId: string): Promise<void> {
  return request<void>(`/social-accounts/${accountId}`, {
    method: "DELETE",
  });
}

export function discoverFacebookPages(accessToken: string): Promise<DiscoveredFacebookPage[]> {
  return request<DiscoveredFacebookPage[]>("/social-accounts/discover-pages", {
    method: "POST",
    body: JSON.stringify({ access_token: accessToken }),
  });
}

export function connectFacebookPageByToken(payload: {
  access_token: string;
  page_id?: string;
  connect_instagram?: boolean;
}): Promise<SocialAccount[]> {
  return request<SocialAccount[]>("/social-accounts/connect-by-token", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function verifySocialAccount(accountId: string): Promise<VerifySocialResult> {
  return request<VerifySocialResult>(`/social-accounts/${accountId}/verify`, {
    method: "POST",
  });
}
