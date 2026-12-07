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

export interface BrandProfile {
  brand_name?: string;
  sector?: string;
  products_or_services?: string[];
  value_proposition?: string;
  audience?: string;
  tone?: string;
  languages?: string[];
  visual_identity?: {
    colors?: string[];
    style?: string;
  };
  forbidden_claims?: string[];
}

export interface ContentPlanItem {
  slot_index: number;
  scheduled_date: string;
  recommended_time?: string;
  platform: "instagram" | "facebook";
  format: string;
  pillar: string;
  topic: string;
  objective: string;
  angle: string;
  key_message?: string;
  cta_direction?: string;
  visual_brief?: string;
}

export interface ContentPlan {
  campaign_summary?: string;
  editorial_pillars?: string[];
  posting_cadence?: string;
  start_date?: string;
  posts_per_week?: number;
  weeks?: number;
  items?: ContentPlanItem[];
}

export interface PostDraft {
  platform: "instagram" | "facebook";
  format?: string;
  title: string;
  hook?: string;
  caption: string;
  cta: string;
  hashtags: string[];
  keywords?: string[];
  visual_prompt_hint?: string;
  language?: string;
  seo_notes?: string[];
}

export interface VisualAsset {
  platform: "instagram" | "facebook";
  format?: string;
  aspect_ratio?: string;
  image_prompt?: string;
  negative_prompt?: string;
  color_palette?: string[];
  text_overlay?: string;
  carousel_slides?: string[];
  alt_text?: string;
  file_path?: string;
  public_url?: string;
  status?: string;
}

export interface SocialAccount {
  id: string;
  platform: "instagram" | "facebook";
  account_name: string;
  external_id: string;
  has_token: boolean;
  created_at: string;
}

export interface QualityReport {
  score: number;
  decision: "accept" | "revise";
  revision_target?: string;
  brand_alignment?: string;
  platform_compliance?: boolean;
  strengths?: string[];
  issues?: string[];
  revision_instructions?: string[];
}

export interface PostRecord {
  id: string;
  campaign_id: string;
  platform: "instagram" | "facebook";
  title: string;
  caption: string;
  cta: string;
  hashtags: string[];
  status: string;
  version: number;
  media_url?: string;
  updated_at?: string;
}

export interface RunWorkflowResponse {
  campaign_id: string;
  post_id: string;
  post_version: number;
  status: string;
  post_draft: PostDraft;
  visual_asset: VisualAsset;
  quality_report: QualityReport;
  content_plan: ContentPlan;
}

export interface PublicationResults {
  platform: "instagram" | "facebook";
  status: "published" | "simulated" | "blocked" | "failed";
  external_post_id?: string;
  permalink?: string;
  published_at?: string;
  error?: string;
}

export interface AnalyticsReport {
  platform: string;
  external_post_id?: string;
  performance_tier: "high" | "medium" | "low";
  kpis: {
    impressions: number;
    reach: number;
    likes: number;
    comments: number;
    shares: number;
    saves: number;
    clicks: number;
    total_interactions: number;
    engagement_rate_pct: number;
    click_through_rate_pct: number;
  };
  summary: string;
  what_worked: string[];
  what_to_improve: string[];
}

export interface LearningRecommendations {
  key_learnings: string[];
  winning_patterns: string[];
  avoid_patterns: string[];
  next_strategy_adjustments: string[];
  memory_entries: string[];
}

export interface DecisionResponse {
  post_id: string;
  version?: number;
  status: string;
  post_draft?: PostDraft;
  quality_report?: QualityReport;
  publication_results?: PublicationResults;
  analytics_report?: AnalyticsReport;
  recommendations?: LearningRecommendations;
}

export interface WorkspaceOverview {
  brand_profile: BrandProfile;
  content_plan: ContentPlan;
  posts: PostRecord[];
  brand_memories: string[];
}
