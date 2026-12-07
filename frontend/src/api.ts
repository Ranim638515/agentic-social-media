import type {
  AgentRun,
  AnalyticsSummary,
  BrandProfile,
  Campaign,
  Post,
  SocialAccount,
  User,
} from "./types";

export const API_BASE =
  (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_URL ||
  "http://localhost:8001";

function getToken(): string {
  return localStorage.getItem("token") || "";
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    ...(init.headers as Record<string, string> | undefined),
  };
  const token = getToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  if (!(init.body instanceof FormData) && !(init.body instanceof URLSearchParams) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const errText = await res.text();
    let msg = errText;
    try {
      const parsed = JSON.parse(errText);
      msg = parsed.detail || errText;
    } catch {
      // ignore
    }
    throw new Error(msg || `Erreur HTTP ${res.status}`);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  register: (payload: { company_name: string; full_name: string; email: string; password: string }) =>
    request<{ access_token: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  login: (email: string, password: string) => {
    const form = new URLSearchParams();
    form.set("username", email);
    form.set("password", password);
    return request<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: form,
    });
  },

  me: () => request<User>("/auth/me"),

  listCampaigns: () => request<Campaign[]>("/campaigns"),
  createCampaign: (name: string, goal: string) =>
    request<Campaign>("/campaigns", {
      method: "POST",
      body: JSON.stringify({ name, goal }),
    }),

  runCampaign: (
    campaignId: string,
    payload: {
      business_description: string;
      platform: string;
      post_format: string;
      image_provider: string;
      demo_mode: boolean;
    }
  ) =>
    request<{
      thread_id: string;
      interrupted: boolean;
      post: Post;
      content_plan: Record<string, unknown>;
    }>(`/workflows/campaigns/${campaignId}/run`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  listCampaignRuns: (campaignId: string) =>
    request<AgentRun[]>(`/workflows/campaigns/${campaignId}/runs`),

  listPosts: () => request<Post[]>("/posts"),

  editPost: (
    postId: string,
    payload: { title?: string; caption?: string; cta?: string; hashtags?: string[] }
  ) =>
    request<Post>(`/posts/${postId}`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  decidePost: (
    postId: string,
    payload: {
      decision: "approve" | "edit" | "revision" | "reject";
      comment?: string;
      target?: "content" | "visual" | "both";
    }
  ) =>
    request<Post>(`/approvals/posts/${postId}/decide`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  publishPost: (postId: string) =>
    request<{
      publication_results: { results: Array<{ platform: string; status: string; external_post_id: string }> };
      analytics_report: { total_reach: number; average_engagement_rate: number; summary: string };
      post: Post;
    }>(`/workflows/posts/${postId}/publish`, {
      method: "POST",
      body: JSON.stringify({ execute_now: true }),
    }),

  getBrandProfile: () => request<BrandProfile>("/brands/profile"),
  analyzeBrand: (business_description: string, campaign_goal: string) =>
    request<BrandProfile>("/brands/profile/analyze", {
      method: "POST",
      body: JSON.stringify({ business_description, campaign_goal }),
    }),

  listSocialAccounts: () => request<SocialAccount[]>("/social-accounts"),
  connectSocialAccount: (payload: {
    platform: "instagram" | "facebook";
    account_name: string;
    external_id: string;
    access_token: string;
  }) =>
    request<SocialAccount>("/social-accounts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getAnalyticsSummary: () => request<AnalyticsSummary>("/workflows/analytics/summary"),

  getConfigStatus: () =>
    request<{ llm_configured: boolean; llm_provider: string; image_provider: string }>(
      "/workflows/config-status"
    ),
};
