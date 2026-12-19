# Andaaz Se — AWS Setup & Configuration Guide

## 1. Supported Region
- Recommended region: **`ap-south-1`** (Mumbai), which supports Amazon S3, Amazon DynamoDB, Amazon Transcribe (`hi-IN` & `en-IN`), and AWS Lambda.

## 2. Amazon S3 (Private Video Storage)
1. Create a private S3 bucket (e.g., `andaaz-se-videos-dev`) with **Block all public access** enabled.
2. Configure CORS on the bucket to allow direct browser `PUT` uploads from the frontend:
   ```json
   [
     {
       "AllowedHeaders": ["*"],
       "AllowedMethods": ["PUT", "GET"],
       "AllowedOrigins": ["http://localhost:3000"],
       "ExposeHeaders": ["ETag"],
       "MaxAgeSeconds": 3000
     }
   ]
   ```

## 3. Amazon DynamoDB
Create a table named `AndaazSeRecipes` with:
- **Partition Key:** `recipe_id` (String)
- **Billing Mode:** On-Demand (`PAY_PER_REQUEST`)

## 4. Least-Privilege IAM Policy
*(Note: `s3:ListBucket` on the bucket ARN is required so `head_object` returns `404` instead of `403` for missing keys.)*
Attach this policy to the backend/Lambda IAM role (never hardcode credentials):
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["s3:ListBucket"],
      "Resource": "arn:aws:s3:::andaaz12"
    },
    {
      "Effect": "Allow",
      "Action": ["s3:PutObject", "s3:GetObject"],
      "Resource": "arn:aws:s3:::andaaz12/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "transcribe:StartTranscriptionJob",
        "transcribe:GetTranscriptionJob"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:GetItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:Scan"
      ],
      "Resource": "arn:aws:dynamodb:ap-south-1:*:table/AndaazSeRecipes"
    }
  ]
}
```

## 5. Environment Variables
Set `USE_IN_MEMORY_STORE=false` in `backend/.env` when running against real AWS resources.

