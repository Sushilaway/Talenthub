# TalentHub — Setup Guide
Candidate Management System with FastAPI + MongoDB backend.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 1 — Install MongoDB
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Download and install MongoDB Community Edition from:
  https://www.mongodb.com/try/download/community

After installing, start MongoDB:
  Windows:  It runs automatically as a service
  Mac:      brew services start mongodb-community
  Linux:    sudo systemctl start mongod

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 2 — Install Python packages
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Open your terminal, go into the backend folder:

  cd talenthub/backend
  pip install -r requirements.txt

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 3 — Start the backend
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Still inside the backend folder, run:

  uvicorn main:app --reload

You should see:
  INFO:     Uvicorn running on http://127.0.0.1:8000

Leave this terminal open while using the app.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## STEP 4 — Open the frontend
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Open talenthub/index.html in your browser.
The top-right corner will show "API Connected" in green.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## API Endpoints (for reference)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  GET    /candidates          — Get all candidates
  GET    /candidates?search=x — Search candidates
  POST   /candidates          — Add one candidate
  POST   /candidates/bulk     — Bulk import from JSON
  PUT    /candidates/{id}     — Update a candidate
  DELETE /candidates/{id}     — Delete one candidate
  DELETE /candidates          — Delete all candidates
  POST   /match               — Match candidates to a JD
  GET    /stats               — Get database statistics
  GET    /docs                — Interactive API docs (Swagger UI)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
## Project Structure
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  talenthub/
  ├── index.html          ← Open this in your browser
  ├── README.txt          ← This file
  └── backend/
      ├── main.py         ← FastAPI application
      └── requirements.txt
