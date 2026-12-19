export type SourceType = "stated" | "observed" | "inferred";

export type JobStatus =
  | "PENDING_UPLOAD"
  | "PROCESSING"
  | "COMPLETED"
  | "FAILED";

export type CueType = "colour" | "texture" | "consistency" | "aroma" | "sound";

export interface TraditionalCue {
  cue_type: CueType;
  description: string;
  source_type: SourceType;
}

export interface StepEvidence {
  type: "audio" | "video";
  timestamp: number;
  excerpt: string;
}

export interface Ingredient {
  name: string;
  quantity: string | null;
  is_vague: boolean;
  source_type: SourceType;
  evidence_timestamps: number[];
  uncertain: boolean;
}

export interface RecipeStep {
  step_number: number;
  instruction: string;
  traditional_cues: TraditionalCue[];
  start_time: number;
  end_time: number;
  source_type: SourceType;
  evidence: StepEvidence[];
  uncertain?: boolean;
}

export interface ConflictFlag {
  timestamp: number;
  audio_claim: string;
  video_observation: string;
  description: string;
}

export interface Recipe {
  recipe_id: string;
  status: JobStatus;
  title: string | null;
  introduction?: string | null;
  prep_time?: string | null;
  cook_time?: string | null;
  language_detected: string | null;
  video_url: string | null;
  created_at?: string;
  ingredients: Ingredient[];
  steps: RecipeStep[];
  traditional_tips?: string[];
  conflicts: ConflictFlag[];
  uncertain_fields: string[];
  clarification_questions?: string[];
  error_message: string | null;
  is_demo?: boolean;
}

export interface RecipeSummary {
  recipe_id: string;
  title: string | null;
  status: JobStatus;
  created_at: string;
  language_detected?: string | null;
  is_demo?: boolean;
}

export interface PresignUploadRequest {
  filename: string;
  content_type: string;
}

export interface PresignUploadResponse {
  recipe_id: string;
  upload_url: string;
  s3_key: string;
  expires_in: number;
}

export interface ProcessRecipeResponse {
  recipe_id: string;
  status: JobStatus;
  message: string;
}

