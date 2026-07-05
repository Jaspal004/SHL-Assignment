# SHL Assessment Recommendation Agent

FastAPI service for the SHL AI Intern assignment. It uses the assignment-provided product catalog in `data/shl_product_catalog.json` and returns only catalog-backed recommendation URLs.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

If you are using an already configured Python environment:

```powershell
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

Health check:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

Chat:

```powershell
Invoke-RestMethod http://localhost:8000/chat -Method Post -ContentType 'application/json' -Body '{"messages":[{"role":"user","content":"Hiring graduate financial analysts. Need numerical reasoning and finance knowledge."}]}'
```

Run tests:

```powershell
python -m pytest
```

Run the offline evaluation benchmark:

```powershell
python scripts/evaluate.py
```

## API

`GET /health`

```json
{"status": "ok"}
```

`POST /chat`

```json
{
  "messages": [
    {"role": "user", "content": "I need to screen admin assistants for Excel and Word daily."}
  ]
}
```

Response schema:

```json
{
  "reply": "string",
  "recommendations": [
    {"name": "string", "url": "string", "test_type": "string"}
  ],
  "end_of_conversation": false
}
```

`recommendations` is an empty array while the agent is clarifying or refusing.

## Deploy

The included `render.yaml` can be used as a Render Blueprint. The included `Procfile` also works on common Python web hosts such as Render/Railway-style environments:

```text
web: uvicorn main:app --host 0.0.0.0 --port $PORT
```

Set the build command to `pip install -r requirements.txt` and the start command to the Procfile command if the platform does not detect it automatically.
