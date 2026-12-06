export interface User {
  id: string;
  tenant_id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface Campaign {
  id: string;
  name: string;
  goal: string;
  status: string;
  created_at: string;
}

export interface PostMedia {
  id: string;
  file_path: string;
  media_type: string;
}

export interface Publication {
  id: string;
  platform: string;
  external_post_id: string;
  status: string;
  error: string;
  published_at: string | null;
}

export interface ApprovalRecord {
  id: string;
  decision: string;
  comment: string;
  post_version: number;
  created_at: string;
}

export interface QualityReport {
  score?: number;
  brand_alignment?: number;
  factual_accuracy?: boolean;
  meta_compliance?: boolean;
  visual_coherence?: number;
  issues?: Array<{ category: string; severity: string; message: string; target: string }>;
  revision_instructions?: string;
  decision?: string;
}

export interface Post {
  id: string;
  campaign_id: string;
  platform: "instagram" | "facebook";
  format: string;
  title: string;
  caption: string;
  cta: string;
  hashtags: string[];
  quality_report: QualityReport;
  status: string;
  version: number;
  scheduled_at: string | null;
  created_at: string;
  updated_at: string;
  media: PostMedia[];
  approvals: ApprovalRecord[];
  publications: Publication[];
}

export interface BrandProfile {
  id: string;
  sector: string;
  audience: string;
  tone: string;
  languages: string[];
  visual_identity: { colors?: string[]; style?: string };
  data: Record<string, unknown>;
  products: Array<{ id: string; name: string; description: string }>;
}

export interface SocialAccount {
  id: string;
  platform: "instagram" | "facebook";
  account_name: string;
  external_id: string;
  has_token: boolean;
  created_at: string;
}

export interface AnalyticsSummary {
  total_publications: number;
  published_count: number;
  failed_count: number;
  total_reach: number;
  total_impressions: number;
  total_engagement: number;
  memories: Array<{
    id: string;
    content: string;
    extra: Record<string, unknown>;
    created_at: string;
  }>;
}

export interface AgentRun {
  id: string;
  agent_name: string;
  status: string;
  output: Record<string, unknown>;
  error: string;
  created_at: string;
}
