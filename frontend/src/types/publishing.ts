import type { GalleryItem } from "./api";

/** Per-image publish state carried on Gallery list items. */
export interface PublishState {
  approved: boolean;
  batch_id: number | null;
  published: boolean;
}

export type GalleryItemWithPublish = GalleryItem & { publish_state?: PublishState | null };

export type BatchStatus = "draft" | "ready" | "publishing" | "published" | "failed" | "needs_check";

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
  image_ids: number[];
  post_url: string | null;
  last_error_code: string | null;
}

export interface PublishingState {
  settings: PublishSettings;
  pool: number[];
  batches: PublishBatch[];
  next_run: { time: string; batch_id: number | null };
}

export interface PublishNotification {
  attempt_id: number;
  batch_id: number | null;
  outcome: string | null;
  error_code: string | null;
  post_url: string | null;
  draft_url: string | null;
  started_at: string;
  finished_at: string | null;
}
