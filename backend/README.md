# Andaaz Se — FastAPI Backend

## Local Setup

1. Create and activate a virtual environment:
   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   ```
   By default, `USE_IN_MEMORY_STORE=true` is enabled for local development without AWS credentials.

4. Run the server:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```
   API docs will be available at `http://localhost:8000/docs`.

5. Run unit tests:
   ```bash
   pytest -v
   ```

