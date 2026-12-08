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
  platform?: "instagram" | "facebook";
  media_type?: "image" | "video";
  format?: string;
  aspect_ratio?: string;
  width?: number;
  height?: number;
  duration_seconds?: number;
  prompt_used?: string;
  image_prompt?: string;
  color_palette?: string[];
  colors_used?: string[];
  text_overlay?: string;
  carousel_slides?: string[];
  alt_text?: string;
  file_path?: string;
  image_url?: string;
  video_url?: string;
  public_url?: string;
  provider?: string;
  status?: string;
  error?: string;
}

export interface SocialAccount {
  id: string;
  platform: "instagram" | "facebook";
  account_name: string;
  external_id: string;
  has_token: boolean;
  created_at: string;
}

export interface QualityIssueItem {
  category?: string;
  severity?: string;
  message: string;
  target?: string;
}

export interface QualityReport {
  score: number;
  decision: "accept" | "revise";
  revision_target?: string;
  brand_alignment?: string | number;
  visual_coherence?: number;
  platform_compliance?: boolean;
  meta_compliance?: boolean;
  factual_accuracy?: boolean;
  strengths?: string[];
  issues?: Array<string | QualityIssueItem>;
  revision_instructions?: string | string[];
}

export interface PostMediaItem {
  id: string;
  file_path: string;
  media_type: "image" | "video" | string;
}

export interface PostRecord {
  id: string;
  campaign_id: string;
  platform: "instagram" | "facebook";
  format?: string;
  title: string;
  caption: string;
  cta: string;
  hashtags: string[];
  quality_report?: QualityReport;
  status: string;
  version: number;
  scheduled_at?: string | null;
  created_at?: string;
  media?: PostMediaItem[];
  media_url?: string;
  updated_at?: string;
}

export interface RunWorkflowResponse {
  thread_id: string;
  interrupted: boolean;
  next_nodes: string[];
  demo_mode: boolean;
  content_plan: ContentPlan;
  visual_asset: VisualAsset;
  post: PostRecord;
  posts?: PostRecord[];
}

export interface SchedulerRunResponse {
  published_count: number;
  published: Array<{
    post_id: string;
    platform: string;
    title: string;
    status: string;
  }>;
}

export interface PlatformPublicationItem {
  platform: "instagram" | "facebook" | string;
  status: string;
  external_post_id?: string;
  published_at?: string;
  error?: string;
}

export interface PublicationResults {
  post_id?: string;
  approved_version?: number;
  results?: PlatformPublicationItem[];
  platform?: string;
  status?: string;
  external_post_id?: string;
}

export interface AnalyticsReport {
  total_impressions?: number;
  total_reach?: number;
  total_engagement?: number;
  average_engagement_rate?: number;
  summary?: string;
  what_worked?: string[];
  what_to_improve?: string[];
  platforms?: Array<{
    platform: string;
    impressions: number;
    reach: number;
    likes: number;
    comments: number;
    shares: number;
    saves: number;
    clicks: number;
    engagement_rate: number;
  }>;
}

export interface LearningRecommendations {
  top_performing_formats?: string[];
  top_performing_pillars?: string[];
  memory_summary?: string;
  recommendations?: Array<{
    category?: string;
    insight: string;
    recommendation: string;
    confidence?: number;
  }>;
  next_strategy_adjustments?: string[];
  winning_patterns?: string[];
}

export interface PublishWorkflowResponse {
  mode: string;
  publication_results: PublicationResults;
  analytics_report: AnalyticsReport;
  recommendations: LearningRecommendations;
  post: PostRecord;
}

export interface AnalyticsSummary {
  total_publications: number;
  published_count: number;
  failed_count: number;
  total_reach: number;
  total_impressions: number;
  total_engagement: number;
  memories: Array<{ id: string; content: string; extra?: unknown; created_at: string }>;
}

export interface ConfigStatus {
  llm_configured: boolean;
  llm_provider: string;
  image_provider: string;
  meta_mock_mode?: boolean;
}

export interface DiscoveredFacebookPage {
  page_id: string;
  name: string;
  category?: string;
  instagram_business_id?: string;
  instagram_username?: string;
  has_pages_manage_posts?: boolean;
}

export interface VerifySocialResult {
  ok: boolean;
  sandbox: boolean;
  id: string;
  name: string;
  message: string;
}
