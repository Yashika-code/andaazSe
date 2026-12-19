# Andaaz Se — Project Plan

## 1. MVP vs. Optional Features

### MVP Features (Hackathon Core)
1. **Direct S3 Video Upload:** Presigned URL generation in FastAPI + drag-and-drop uploader in Next.js.
2. **Speech Extraction & Transcription:** Amazon Transcribe integration with Hindi/Indian English (`hi-IN` / `en-IN`) language identification and timestamped segments.
3. **Visual Frame Analysis:** FFmpeg keyframe/interval extraction + Amazon Bedrock multimodal analysis (after verifying model availability in the target region).
4. **Strands Agents Pipeline:** Timestamp alignment, ingredient/action extraction, traditional sensory cue preservation, conflict detection, and `null`/uncertain handling.
5. **DynamoDB Persistence:** Store job status and structured recipe JSON.
6. **Interactive Recipe Viewer:** Synced HTML5 video player where clicking a step or evidence badge seeks to the exact timestamp, plus clear `stated` / `observed` / `inferred` badges and conflict alerts.

### Optional / Post-MVP Features
1. **AWS Lambda + SQS Trigger:** Offload video processing from FastAPI background tasks to serverless Lambda workers.
2. **User Editing & Verification:** Allow users to resolve `uncertain` fields or confirm/dismiss flagged conflicts.
3. **Custom Transcribe Vocabulary:** Add domain-specific Hindi/regional cooking terms (e.g., *kadhai*, *bhunna*, *tadka*, *chashni*) to improve transcription accuracy.
4. **Multi-Language Output Toggle:** View the generated recipe in English, Hindi, or Hinglish.
5. **Export Options:** Export recipe as PDF or Markdown.

---

## 2. Implementation Phases

### Phase 1: Foundation & AWS Verification
- Set up `backend/` (FastAPI, Pydantic schemas, `boto3` config) and `frontend/` (Next.js, TypeScript, Tailwind CSS).
- Verify AWS credentials, S3 bucket CORS, DynamoDB table (`AndaazSeRecipes`), and available Bedrock multimodal models in the target region.

### Phase 2: Upload & Storage Pipeline
- Implement `POST /api/uploads/presign` and DynamoDB `PENDING_UPLOAD` state.
- Build `VideoUploader` component in Next.js for direct S3 `PUT`.

### Phase 3: Audio & Visual Extraction
- Implement `transcribe_service.py` (Amazon Transcribe job + polling/parsing).
- Implement `video_service.py` (FFmpeg frame extraction) and `bedrock_service.py` (multimodal frame analysis).

### Phase 4: Strands Agents & Synchronization
- Implement `pipeline.py` using Strands Agents to align audio/video timestamps, detect conflicts, preserve vague expressions, and output the strict recipe schema.

### Phase 5: Frontend Recipe Experience & Testing
- Build `/recipes/[id]` with `SyncedVideoPlayer`, `IngredientList`, `RecipeStepCard`, and `ConflictAlertBanner`.
- Test end-to-end with a sample cooking video and verify all strict rules (no fabrication, source tags, conflict flags).

