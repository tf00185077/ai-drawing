/** Per-image publish state carried on Gallery list items. */
export interface PublishState {
  approved: boolean;
  batch_id: number | null;
  published: boolean;
  previous_batch_id?: number | null;
  captured_at?: string | null;
  verification_pending?: boolean;
}

export type BatchStatus = "draft" | "ready" | "publishing" | "published" | "failed" | "needs_check";

export const batchLabels: Record<BatchStatus, string> = {
  draft: "草稿", ready: "就緒", publishing: "發佈中", published: "已發布", failed: "失敗", needs_check: "待確認",
};

export interface PublishMedia {
  name: string;
  image_id: number | null;
  url: string;
  modified: boolean;
}

export interface UploadSnapshot {
  attempt_id: number;
  captured_at: string | null;
  reconstructed?: boolean;
  title: string;
  tier: string;
  files: PublishMedia[];
  excluded: string[];
  post_url: string | null;
  archive_pending: boolean;
}

export interface BatchFolder {
  enabled: boolean;
  path: string | null;
  files: PublishMedia[];
  pending: string[];
  captured: UploadSnapshot | null;
  history: UploadSnapshot[];
  reconstructed?: boolean;
  archived?: boolean;
}

export interface PublishSettings {
  publish_time: string;
  default_tier: string | null;
  min_images: number;
  max_images: number;
  paused: boolean;
}

export interface PublishBatch {
  id: number;
  name: string | null;
  status: BatchStatus;
  queue_position: number | null;
  tier: string | null;
  tier_override?: string | null;
  working_tier?: string | null;
  membership_pending?: boolean;
  active_attempt_id?: number | null;
  upload?: {
    attempt_id: number;
    captured_at: string;
    confirmed: boolean;
    archived: boolean;
    archive_error: string | null;
    names: string[];
  } | null;
  image_ids: number[];
  post_url: string | null;
  last_error_code: string | null;
  last_error_hint?: string | null;
  recovery_attempt_id?: number | null;
}

export interface PublishingState {
  folders_enabled?: boolean;
  folder_error?: string | null;
  settings: PublishSettings;
  pool: number[];
  batches: PublishBatch[];
  next_run: { time: string; batch_id: number | null };
}

export interface PublishAttempt {
  attempt_id: number;
  batch_id: number | null;
  outcome: string | null;
  error_code: string | null;
  error_hint?: string | null;
  post_url: string | null;
  draft_url: string | null;
  started_at: string;
  finished_at: string | null;
}
