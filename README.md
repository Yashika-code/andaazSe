# Andaaz Se 🍲
### Preserving Traditional Kitchen Wisdom

**Andaaz Se** is an AI-powered platform that transforms cooking videos and family recipe narrations into structured, easy-to-follow recipes.

Traditional recipes are often passed down through generations using verbal instructions such as *"thoda sa namak"*, *"achhe se bhun lo"*, or *"jab tak mixture gaadha na ho jaye"*. These instructions contain valuable cooking knowledge, but they are rarely documented in a consistent format.

Andaaz Se aims to preserve this knowledge by combining speech understanding and visual analysis to generate structured recipes with ingredients, cooking steps, sensory cues, and video timestamps.

---

## ✨ Key Features

- **Video-to-Recipe Conversion:** Upload a cooking video to generate a structured recipe.
- **Direct MP4 URL Support:** Generate recipes using publicly accessible direct MP4 video links.
- **AI Speech Understanding:** Extract cooking instructions and ingredient information from spoken narration.
- **Visual Cooking Analysis:** Analyze video frames to understand visible cooking actions and preparation stages.
- **Ingredient Extraction:** Identify ingredients and quantities when mentioned in the narration.
- **Traditional Measurements:** Preserve non-exact expressions such as "thoda sa" instead of forcing inaccurate measurements.
- **Structured Cooking Steps:** Convert unstructured narration into clear, beginner-friendly instructions.
- **Sensory Cues:** Capture useful observations related to colour, texture, consistency, and cooking stages.
- **Timestamp-Based Evidence:** Connect generated instructions to relevant portions of the source video.
- **Recipe Dashboard:** View processing status and access generated recipes.

---

## 🛠️ Tech Stack

### Frontend
- Next.js
- React.js
- TypeScript
- Tailwind CSS

### Backend
- Python
- FastAPI
- Pydantic
- Background task processing

### AI and Processing
- Google Gemini for transcription and reasoning
- Gemini visual analysis for cooking-video understanding
- FFmpeg for audio and video processing
- AI-based audio-visual alignment

### AWS and Deployment
- Amazon S3 for video storage
- Amazon DynamoDB for recipe data
- AWS IAM for access management
- Render for backend deployment
- Vercel for frontend deployment
- Docker for backend containerization

---

## 🏗️ System Architecture

```text
              User
                |
                v
        Next.js Frontend
                |
        Upload Video / MP4 URL
                |
                v
          FastAPI Backend
                |
                v
          Amazon S3
                |
                v
       Video Processing Pipeline
                |
        +-------+-------+
        |               |
        v               v
   Audio Extraction   Frame Extraction
        |               |
        v               v
   Gemini Speech     Gemini Visual
   Understanding     Analysis
        |               |
        +-------+-------+
                |
                v
       Audio-Visual Alignment
                |
                v
       Structured Recipe Generation
                |
                v
         Amazon DynamoDB
                |
                v
        Recipe Dashboard
                |
                v
      Generated Recipe Details
```

---

## ⚙️ How It Works

1. The user uploads a cooking video or provides a direct MP4 URL.
2. The backend stores the video in Amazon S3.
3. FFmpeg extracts the audio and relevant video frames.
4. Gemini processes the audio to understand spoken ingredients and instructions.
5. Visual analysis identifies cooking actions and visible changes in the food.
6. The processing pipeline aligns spoken instructions with visual observations.
7. The system generates a structured recipe containing ingredients, steps, sensory cues, and source timestamps.
8. The generated recipe is stored in DynamoDB and displayed on the dashboard.

---

## 🚀 Getting Started

### Prerequisites

Make sure you have the following installed:

- Node.js and npm
- Python 3.10+
- FFmpeg
- Git
- AWS account
- Google Gemini API key

### 1. Clone the Repository

```bash
git clone https://github.com/Yashika-code/andaazSe.git
cd andaazSe
```

### 2. Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create and activate a virtual environment:

```bash
python -m venv venv
```

Windows:

```powershell
venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file inside the backend directory:

```env
APP_ENV=development
AWS_REGION=ap-south-1
S3_BUCKET_NAME=your-s3-bucket-name
DYNAMODB_TABLE_NAME=your-dynamodb-table-name

AWS_ACCESS_KEY_ID=your-aws-access-key
AWS_SECRET_ACCESS_KEY=your-aws-secret-key

GEMINI_API_KEY=your-gemini-api-key
GEMINI_ENABLED=true

USE_IN_MEMORY_STORE=false
LOG_LEVEL=INFO
```

Add any additional environment variables required by your configured AI providers.

**Important:** Never commit `.env` files, AWS credentials, or API keys to GitHub.

Start the backend:

```bash
uvicorn app.main:app --reload
```

Backend runs at:

```text
http://127.0.0.1:8000
```

API documentation:

```text
http://127.0.0.1:8000/docs
```

### 3. Frontend Setup

Open a new terminal and navigate to the frontend directory:

```bash
cd frontend
```

Install dependencies:

```bash
npm install
```

Create `.env.local`:

```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000/api
```

Start the frontend:

```bash
npm run dev
```

Open:

```text
http://localhost:3000
```

---

## ☁️ AWS Configuration

The application uses AWS services for persistent storage and recipe management.

### Amazon S3
- Stores uploaded cooking videos.
- Uses presigned URLs for secure video uploads and downloads.
- Keeps the bucket private.

### Amazon DynamoDB
- Stores recipe information and processing status.
- Uses `recipe_id` as the partition key.

Configure the required AWS permissions and environment variables before running the application with persistent storage enabled.

---

## 🔗 API Overview

| Endpoint | Method | Purpose |
|---|---|---|
| `/api/health` | GET | Check backend health |
| `/api/uploads/presigned-url` | POST | Generate a video upload URL |
| `/api/uploads/complete` | POST | Confirm video upload |
| `/api/recipes/{recipe_id}/process` | POST | Start recipe processing |
| `/api/recipes/from-url` | POST | Generate a recipe from a direct MP4 URL |
| `/api/recipes/{recipe_id}/status` | GET | Check processing status |
| `/api/recipes` | GET | Retrieve available recipes |
| `/api/recipes/{recipe_id}` | GET | Retrieve recipe details |

Refer to the FastAPI Swagger documentation at `/docs` for request and response schemas.

---

## 🌐 Live Demo

- **Frontend:** https://andaaz-se-omega.vercel.app/
- **Backend API:** https://andaazse.onrender.com
- **API Health Check:** https://andaazse.onrender.com/api/health

---

## 🔮 Future Scope

- User authentication and personal recipe accounts.
- Integration with YouTube and other supported video platforms.
- Support for more Indian languages and regional cooking styles.
- Personal digital family cookbooks.
- Improved visual understanding of gestures, cooking techniques, and ingredient quantities.
- Better preservation of regional culinary traditions and family-specific cooking methods.

---

## 🎯 Vision

Every family has recipes worth remembering, and every traditional kitchen has knowledge worth preserving.

**Andaaz Se — Preserving Traditional Kitchen Wisdom.**

---

## 👩‍💻 Author

**Yashika Soni**

- GitHub: https://github.com/Yashika-code
- LinkedIn: https://www.linkedin.com/in/yashika-soni1/

