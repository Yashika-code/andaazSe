# Andaaz Se — API Specification

Base URL: `http://localhost:8000/api` (development)

---

## 1. Health Check
### `GET /health`
Returns service health and configuration readiness (without exposing secrets).

**Response `200 OK`:**
```json
{
  "status": "ok",
  "service": "andaaz-se-api"
}
```

---

## 2. Generate Presigned S3 Upload URL
### `POST /uploads/presign`
Creates a new recipe job record (`PENDING_UPLOAD`) in DynamoDB and returns a presigned S3 `PUT` URL for direct browser-to-S3 upload.

**Request Body:**
```json
{
  "filename": "gajar_halwa.mp4",
  "content_type": "video/mp4"
}
```

**Response `200 OK`:**
```json
{
  "recipe_id": "550e8400-e29b-41d4-a716-446655440000",
  "upload_url": "https://<bucket>.s3.<region>.amazonaws.com/uploads/550e8400-.../raw.mp4?...",
  "s3_key": "uploads/550e8400-e29b-41d4-a716-446655440000/raw.mp4",
  "expires_in": 900
}
```

---

## 3. Trigger Video Processing
### `POST /recipes/{recipe_id}/process`
Triggers the asynchronous pipeline (Amazon Transcribe -> FFmpeg + Bedrock Multimodal -> Strands Agents -> DynamoDB).

**Response `202 Accepted`:**
```json
{
  "recipe_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "PROCESSING",
  "message": "Video processing started."
}
```

---

## 4. Get Recipe & Processing Status
### `GET /recipes/{recipe_id}`
Returns the current processing status or the completed structured recipe.

**Response `200 OK` (Completed):**
```json
{
  "recipe_id": "550e8400-e29b-41d4-a716-446655440000",
  "status": "COMPLETED",
  "title": "Gajar Ka Halwa",
  "language_detected": "hi-IN",
  "video_url": "https://<presigned-get-url>",
  "ingredients": [
    {
      "name": "Gajar (Carrots)",
      "quantity": "1 kg",
      "is_vague": false,
      "source_type": "stated",
      "evidence_timestamps": [12.4],
      "uncertain": false
    },
    {
      "name": "Ghee",
      "quantity": "thoda sa (as stated)",
      "is_vague": true,
      "source_type": "stated",
      "evidence_timestamps": [45.0],
      "uncertain": false
    }
  ],
  "steps": [
    {
      "step_number": 1,
      "instruction": "Heat ghee in a heavy-bottomed pan and add grated carrots.",
      "traditional_cues": [
        {
          "cue_type": "colour",
          "description": "Carrots turn slightly bright orange as they coat in ghee",
          "source_type": "observed"
        }
      ],
      "start_time": 44.0,
      "end_time": 68.5,
      "source_type": "stated",
      "evidence": [
        {
          "type": "audio",
          "timestamp": 45.0,
          "excerpt": "Ab isme thoda sa ghee daal ke gajar bhunenge"
        },
        {
          "type": "video",
          "timestamp": 52.0,
          "excerpt": "Grated orange carrots being stirred in a kadhai"
        }
      ]
    }
  ],
  "conflicts": [],
  "uncertain_fields": ["prep_time", "servings"],
  "error_message": null
}
```

---

## 5. List Recipes
### `GET /recipes`
Returns a summary list of all recipes in DynamoDB.

**Response `200 OK`:**
```json
{
  "recipes": [
    {
      "recipe_id": "550e8400-e29b-41d4-a716-446655440000",
      "title": "Gajar Ka Halwa",
      "status": "COMPLETED",
      "created_at": "2026-12-18T13:30:00Z"
    }
  ]
}
```

---

## 6. Error Responses
Standard HTTP error format:
```json
{
  "detail": "Recipe not found."
}
```
- `400 Bad Request`: Invalid file type or missing parameters.
- `404 Not Found`: `recipe_id` does not exist.
- `500 Internal Server Error`: Unexpected backend or AWS service failure.

