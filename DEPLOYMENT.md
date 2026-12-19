# Andaaz Se — AWS Deployment Guide

> **Note:** Live AWS deployment and production verification require configured AWS credentials (`aws login` or IAM role) and have **not** been executed in this local environment.

---

## 1. AWS Resource List (`ap-south-1`)
| Resource | Service | Purpose |
| :--- | :--- | :--- |
| `andaaz-se-videos-prod` | Amazon S3 | Private video & frame storage (Block Public Access ON) |
| `AndaazSeRecipes` | Amazon DynamoDB | Recipe metadata, status, and structured output (`PK: recipe_id`) |
| `andaaz-se-api` | AWS App Runner (or ECS Fargate) | Hosts FastAPI backend container (`backend/Dockerfile`) |
| `andaaz-se-web` | AWS Amplify Hosting | Hosts Next.js frontend (`frontend/`) |
| `andaaz-se-api-role` | AWS IAM Role | Least-privilege role for S3, Transcribe, Bedrock, DynamoDB |
| `/aws/apprunner/andaaz-se-api` | Amazon CloudWatch Logs | Backend request & error monitoring |

---

## 2. Deployment Instructions

### A. Configure S3 & DynamoDB
1. Create private S3 bucket `andaaz-se-videos-prod` with **Block all public access** enabled and CORS configured for your Amplify frontend domain.
2. Create DynamoDB table `AndaazSeRecipes` with Partition Key `recipe_id` (String).

### B. Deploy FastAPI Backend (App Runner / ECS)
1. Build and push `backend/Dockerfile` to Amazon ECR:
   ```bash
   docker build -t andaaz-se-api ./backend
   ```
2. Create an App Runner service pointing to the ECR image on port `8000`, attaching `andaaz-se-api-role` (see `backend/AWS_SETUP.md` for the least-privilege IAM policy).

### C. Deploy Next.js Frontend (AWS Amplify)
1. Connect your repository to AWS Amplify Hosting with app root `frontend/`.
2. Set `NEXT_PUBLIC_API_BASE_URL` to your App Runner HTTPS URL (e.g., `https://<service>.ap-south-1.awsapprunner.com/api`).

---

## 3. Environment Variables

### Backend (`backend/.env` / App Runner env)
| Variable | Example | Description |
| :--- | :--- | :--- |
| `APP_ENV` | `production` | Runtime environment |
| `LOG_LEVEL` | `INFO` | Logging verbosity |
| `CORS_ORIGINS` | `https://<amplify-domain>` | Allowed frontend origins |
| `AWS_REGION` | `ap-south-1` | Target AWS region |
| `S3_BUCKET_NAME` | `andaaz-se-videos-prod` | Private S3 bucket name |
| `DYNAMODB_TABLE_NAME` | `AndaazSeRecipes` | DynamoDB table name |
| `USE_IN_MEMORY_STORE` | `false` | Must be `false` in production |

### Frontend (`frontend/.env.local` / Amplify env)
| Variable | Example | Description |
| :--- | :--- | :--- |
| `NEXT_PUBLIC_API_BASE_URL` | `https://<api-domain>/api` | FastAPI backend base URL |

---

## 4. Production Testing Checklist
- [ ] `GET /api/health` returns `{"status": "ok"}` over HTTPS.
- [ ] `POST /api/uploads/presign` returns a valid S3 presigned URL.
- [ ] Direct browser `PUT` upload to S3 succeeds and respects CORS.
- [ ] `POST /api/recipes/{id}/process` starts Amazon Transcribe (`hi-IN`).
- [ ] Bedrock multimodal model availability is verified in `ap-south-1`.
- [ ] Completed recipe is persisted in `AndaazSeRecipes` and rendered on `/recipes/[id]`.

