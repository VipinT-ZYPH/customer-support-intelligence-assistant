# Customer Support Intelligence frontend

The frontend is a React, TypeScript, and Vite application for the existing FastAPI customer-support backend. It uses a centralized Fetch API service, reusable dashboard components, Tailwind CSS, Lucide icons, and Recharts. The UI does not provide mock API data; unavailable backend values are shown as unavailable.

## Requirements and installation

- Node.js 20.19+ or 22.12+
- The Python backend and its dependencies (see the repository root README)

```powershell
cd frontend
npm install
Copy-Item .env.example .env
```

## Environment configuration

`VITE_API_BASE_URL` is the backend base URL. The default is `http://127.0.0.1:8000`.

```dotenv
VITE_API_BASE_URL=http://127.0.0.1:8000
```

The FastAPI application allows the local Vite origins on ports 5173 and 5174, including both `localhost` and `127.0.0.1`. If Vite is configured to use a different origin, update the backend CORS allowlist.

## Development and production

Start the backend from the repository root:

```powershell
uvicorn app.main:app --reload
```

Start the frontend in a second terminal:

```powershell
cd frontend
npm run dev
```

Open the local Vite URL printed in the terminal. Build the production assets with:

```powershell
npm run build
```

## Architecture

- `src/services/api.ts` centralizes base URL configuration, request timeouts, JSON handling, and HTTP/network errors.
- `src/types/api.ts` defines TypeScript shapes based on the FastAPI Pydantic models and generated OpenAPI schema.
- `src/components/` contains reusable navigation and UI primitives.
- `src/pages/` contains the Overview, AI Support Chat, Knowledge Base, Retrieval Inspector, Evaluation, and System Health screens.

## Backend integration

The application calls `GET /health`, `GET /documents`, `POST /ingest`, `POST /retrieval`, `POST /query`, `GET /evaluation`, and `POST /evaluation/run`.

The backend's ingestion endpoint accepts JSON parameters and scans the server's `data/<category>` folders for PDF, TXT, and Markdown files. It does not accept file uploads, and the frontend does not imply that it does. The evaluation API exposes the latest persisted report rather than a history endpoint, so only that report and the current run's per-question results are visualized.
