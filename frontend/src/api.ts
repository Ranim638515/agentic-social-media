import type {
  Campaign,
  DecisionResponse,
  RunWorkflowResponse,
  SocialAccount,
  User,
  WorkspaceOverview,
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

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(options.headers || {});
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (options.body && !(options.body instanceof URLSearchParams) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let message = `Erreur HTTP ${res.status}`;
    try {
      const err = await res.json();
      if (typeof err?.detail === "string") {
        message = err.detail;
      } else if (Array.isArray(err?.detail) && err.detail[0]?.msg) {
        message = err.detail[0].msg;
      }
    } catch {
      const txt = await res.text();
      if (txt) message = txt;
    }
    throw new Error(message);
  }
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

export function fetchOverview(): Promise<WorkspaceOverview> {
  return request<WorkspaceOverview>("/workflow/overview");
}

export function runCampaignWorkflow(
  campaignId: string,
  payload: {
    business_description: string;
    start_date: string;
    posts_per_week: number;
    weeks: number;
  }
): Promise<RunWorkflowResponse> {
  return request<RunWorkflowResponse>(`/workflow/campaigns/${campaignId}/run`, {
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
  }
): Promise<{ post_id: string; version: number; status: string }> {
  return request(`/workflow/posts/${postId}/edit`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function submitDecision(
  postId: string,
  payload: {
    decision: "approve" | "revision" | "reject";
    comment: string;
    raw_metrics?: Record<string, number>;
  }
): Promise<DecisionResponse> {
  return request<DecisionResponse>(`/workflow/posts/${postId}/decision`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function attachPostMediaUrl(
  postId: string,
  publicUrl: string
): Promise<{ post_id: string; media_url: string }> {
  return request(`/workflow/posts/${postId}/media`, {
    method: "PATCH",
    body: JSON.stringify({ public_url: publicUrl }),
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
