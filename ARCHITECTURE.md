# Andaaz Se — System Architecture

## 1. Overview
**Andaaz Se** is an AI-powered application that converts traditional home-cooking videos (e.g., Hindi/Hinglish narration) into structured, beginner-friendly recipes while preserving traditional sensory cues (colour, texture, consistency, aroma) and maintaining strict source traceability.

### Core Design Principles
- **Zero Fabrication:** Never invent ingredients, quantities, timings, or observations not present in the video/audio.
- **Preserve Traditional Expressions:** Keep vague expressions (e.g., *"thoda sa"*, *"andaaz se"*, *"jab tak ghee na chhode"*) intact alongside any visual context, rather than converting them into arbitrary exact measurements.
- **Epistemic Transparency:** Every recipe element is tagged by its source: `stated` (audio), `observed` (video), or `inferred` (AI synthesis), with timestamps.
- **Conflict & Uncertainty Handling:** Disagreements between audio and video are explicitly flagged; unresolvable details are marked `null` or `uncertain`.
- **Security:** No AWS credentials in frontend code; no hardcoded secrets.

---

## 2. High-Level Architecture

```mermaid
flowchart TD
    User["User (Browser)"] -->|1. Request Upload URL| FE["Next.js Frontend (TS + Tailwind)"]
    FE -->|2. POST /api/uploads/presign| API["FastAPI Backend (Python + boto3)"]
    API -->|3. Generate Presigned PUT URL| S3["Amazon S3 (Video & Frames)"]
    FE -->|4. Direct Upload| S3
    FE -->|5. POST /api/recipes/process| API
    API -->|6. Trigger Async Pipeline| Worker["Background Worker / AWS Lambda"]
    
    Worker -->|7a. Start Transcription Job| Transcribe["Amazon Transcribe"]
    Worker -->|7b. Extract Keyframes (FFmpeg)| S3
    Transcribe -->|8a. Timestamped Transcript| Worker
    S3 -->|8b. Sampled Frames| Bedrock["Amazon Bedrock (Multimodal Model)"]
    Bedrock -->|8c. Visual Observations + Timestamps| Worker
    
    Worker -->|9. Orchestrate & Align| Strands["Strands Agents Pipeline"]
    Strands -->|10. Save Structured Recipe| DDB["Amazon DynamoDB"]
    
    FE -->|11. Poll GET /api/recipes/{id}| API
    API -->|12. Read Recipe & Status| DDB
```

---

## 3. End-to-End Data Flow

1. **Upload Initiation:**
   - User selects a cooking video on the Next.js frontend.
   - Frontend calls `POST /api/uploads/presign` with filename and content type.
   - FastAPI generates an S3 presigned `PUT` URL (scoped to `uploads/{recipe_id}/raw.{ext}`) and creates an initial `PENDING_UPLOAD` record in DynamoDB.
2. **Direct S3 Upload:**
   - Frontend uploads the video directly to Amazon S3 using the presigned URL (avoiding backend memory/bandwidth bottlenecks).
3. **Processing Trigger:**
   - Frontend calls `POST /api/recipes/{recipe_id}/process`.
   - FastAPI updates DynamoDB status to `PROCESSING` and enqueues/invokes the processing pipeline (local async worker for hackathon MVP, or AWS Lambda/SQS for production).
4. **Audio Extraction & Transcription:**
   - Amazon Transcribe processes the audio track from S3, configured for Hindi (`hi-IN`) / Indian English (`en-IN`) or automatic language identification, returning word-level and segment-level timestamps.
5. **Frame Extraction & Visual Analysis:**
   - FFmpeg extracts frames at fixed intervals (e.g., every 3–5 seconds) plus scene-change keyframes.
   - After verifying Bedrock model availability in the target AWS region, sampled frames (with their exact timestamps) are sent to an Amazon Bedrock multimodal model to describe visible ingredients, utensils, actions, and state changes (colour, texture, consistency).
6. **Timestamp Synchronization & Strands Agents Processing:**
   - Transcript segments and visual frame observations are aligned by timestamp windows.
   - Strands Agents synthesize the aligned timeline into structured ingredients, beginner-friendly steps, traditional cues, and conflict/uncertainty flags.
7. **Persistence & Retrieval:**
   - The final structured recipe JSON is stored in DynamoDB (`COMPLETED` or `FAILED`).
   - Frontend polls `GET /api/recipes/{recipe_id}` and renders the interactive recipe with video-synced timestamps.

---

## 4. Frontend Pages & Components (Next.js + TypeScript + Tailwind CSS)

### Pages
- `/` — **Home / Recipe Gallery:** Lists processed recipes, upload CTA, and sample demo recipes.
- `/upload` — **Video Upload & Processing:** Drag-and-drop video uploader, S3 upload progress bar, processing stage indicator (`Uploading` -> `Transcribing` -> `Analyzing Video` -> `Synthesizing Recipe`).
- `/recipes/[id]` — **Interactive Recipe View:** Split-screen or stacked layout with video player on one side and structured recipe on the other.

### Key Components
- `VideoUploader`: Handles presigned URL request and direct S3 `PUT` with progress tracking.
- `ProcessingStatusStepper`: Polls `/api/recipes/{id}` and displays current pipeline stage.
- `SyncedVideoPlayer`: HTML5 video player that seeks to `[start_time]` when a user clicks any recipe step or evidence badge.
- `IngredientList`: Displays ingredients with quantities (preserving vague terms like *"thoda sa"*), uncertainty badges, and source tags (`stated` / `observed`).
- `RecipeStepCard`: Displays beginner-friendly instruction, traditional sensory cues (colour/texture/consistency), source evidence chips, and timestamp link.
- `ConflictAlertBanner`: Highlights any audio-vs-video disagreements detected by the pipeline.

---

## 5. DynamoDB Data Model

A single-table or primary `AndaazSeRecipes` table keyed by `recipe_id` (Partition Key, String):

| Attribute | Type | Description |
| :--- | :--- | :--- |
| `recipe_id` (PK) | String (UUID) | Unique identifier for the recipe/job |
| `status` | String | `PENDING_UPLOAD`, `PROCESSING`, `COMPLETED`, `FAILED` |
| `created_at` | String (ISO-8601) | Creation timestamp |
| `updated_at` | String (ISO-8601) | Last update timestamp |
| `video_s3_key` | String | S3 object key for the uploaded video |
| `title` | String \| Null | Dish name (or `null` if undetermined) |
| `language_detected` | String \| Null | Detected primary language (e.g., `hi-IN`, `en-IN`) |
| `ingredients` | List\<Map\> | Structured ingredients with `name`, `quantity`, `is_vague`, `source_type`, `evidence_timestamps` |
| `steps` | List\<Map\> | Ordered steps with `step_number`, `instruction`, `traditional_cues`, `start_time`, `end_time`, `source_type`, `evidence` |
| `conflicts` | List\<Map\> | Detected audio/video mismatches with `timestamp`, `audio_claim`, `video_observation`, `description` |
| `uncertain_fields` | List\<String\> | Fields that could not be reliably determined |
| `error_message` | String \| Null | Error details if `status == FAILED` |

---

## 6. S3 Video Upload Architecture
- **Bucket Structure:**
  - `uploads/{recipe_id}/raw.{ext}` — Original uploaded video.
  - `frames/{recipe_id}/frame_{timestamp}.jpg` — Extracted keyframes for Bedrock analysis.
- **Presigned URLs:** FastAPI uses `boto3.client("s3").generate_presigned_url("put_object", ...)` with a short expiry (e.g., 15 minutes) and strict `ContentType` constraints.
- **CORS Policy:** S3 bucket configured to allow `PUT` and `GET` from the Next.js frontend origin.

---

## 7. Amazon Transcribe Integration
- **Job Configuration:** `start_transcription_job` via `boto3` pointing to the S3 video URI.
- **Language Handling:** Use `IdentifyLanguage=True` with `LanguageOptions=["hi-IN", "en-IN"]` to handle Hindi and Hinglish code-switching.
- **Output Parsing:** Parse the Transcribe JSON output to extract timestamped segments (`start_time`, `end_time`, `transcript`) and word-level confidence scores.

---

## 8. Strands Agents Orchestration
Strands Agents coordinate the multi-step reasoning pipeline using structured tools and strict system prompts:
1. **Transcript Analyst Agent:** Extracts spoken ingredients, quantities (preserving vague terms like *"thoda sa"*), and actions with exact `[start_time, end_time]` citations.
2. **Visual Analyst Agent:** Summarizes Bedrock multimodal frame outputs into timestamped visual events (ingredients added, colour/texture/consistency changes).
3. **Alignment & Conflict Agent:** Matches spoken segments with visual events within a ±5s window, flags contradictions (e.g., speaker says "add 1 spoon" while video shows a full bowl), and marks unverified claims.
4. **Recipe Synthesizer Agent:** Produces the final beginner-friendly recipe JSON, enforcing `null`/uncertain for missing data and attaching `stated` / `observed` / `inferred` tags to every step.

---

## 9. Audio & Video Timestamp Synchronization
- **Segmentation:** Audio transcript is grouped into logical action segments `[t_start, t_end]`.
- **Frame Matching:** For each audio segment, frames within `[t_start - 5s, t_end + 5s]` are retrieved.
- **Visual-Only Events:** Frames that show significant state changes (e.g., browning, boiling) without corresponding speech are preserved as `observed`-only steps or cues.

---

## 10. Required AWS Services & IAM Permissions
The backend/worker IAM role requires least-privilege permissions for:
- **Amazon S3:** `s3:PutObject`, `s3:GetObject`, `s3:ListBucket` on the project bucket.
- **Amazon Transcribe:** `transcribe:StartTranscriptionJob`, `transcribe:GetTranscriptionJob`.
- **Amazon Bedrock:** `bedrock:InvokeModel` (for the verified multimodal model in the configured region).
- **Amazon DynamoDB:** `dynamodb:PutItem`, `dynamodb:GetItem`, `dynamodb:UpdateItem`, `dynamodb:Scan` / `Query` on `AndaazSeRecipes`.
- **AWS Lambda (if used):** `lambda:InvokeFunction` and CloudWatch Logs (`logs:CreateLogGroup`, `logs:CreateLogStream`, `logs:PutLogEvents`).

---

## 11. Technical Limitations & Fallback Strategies
- **Hinglish Code-Switching:** Amazon Transcribe may misspell Hindi words in Roman script or English words in Devanagari. *Fallback:* Pass raw transcript + phonetic context to Strands Agents with instructions to preserve original meaning without fabricating.
- **Bedrock Model Availability / Throttling:** Specific multimodal models may not be enabled in all regions. *Fallback:* Verify model availability at startup/config; implement exponential backoff and frame-sampling rate reduction if throttled.
- **Long Videos / Timeouts:** Processing >10-minute videos synchronously will time out HTTP requests. *Fallback:* Asynchronous job pattern (`202 Accepted` + polling) and frame sampling capped at a maximum frame budget.
- **Audio/Video Drift or Missing Audio:** *Fallback:* If audio is silent or unintelligible, rely on `observed`-only visual steps and mark spoken details as `uncertain`.

---

## 12. Proposed Folder Structure

```text
winter-hack/
├── ARCHITECTURE.md
├── API_SPECIFICATION.md
├── PROJECT_PLAN.md
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI entrypoint
│   │   ├── config.py               # Environment & AWS config (no hardcoded secrets)
│   │   ├── models/
│   │   │   └── schemas.py          # Pydantic models (Recipe, Step, Conflict, etc.)
│   │   ├── services/
│   │   │   ├── s3_service.py       # Presigned URLs & S3 helpers
│   │   │   ├── transcribe_service.py
│   │   │   ├── bedrock_service.py  # Multimodal frame analysis
│   │   │   ├── video_service.py    # FFmpeg frame extraction
│   │   │   └── dynamodb_service.py
│   │   ├── agents/
│   │   │   └── pipeline.py         # Strands Agents orchestration
│   │   └── api/
│   │       └── routes.py           # FastAPI endpoints
│   ├── requirements.txt
│   └── .env.example
└── frontend/
    ├── src/
    │   ├── app/
    │   │   ├── page.tsx            # Home / Gallery
    │   │   ├── upload/page.tsx     # Upload & Processing
    │   │   └── recipes/[id]/page.tsx
    │   ├── components/
    │   │   ├── VideoUploader.tsx
    │   │   ├── SyncedVideoPlayer.tsx
    │   │   ├── RecipeStepCard.tsx
    │   │   ├── IngredientList.tsx
    │   │   └── ConflictAlertBanner.tsx
    │   └── lib/
    │       └── api.ts              # Typed backend API client
    ├── package.json
    └── .env.local.example
```

