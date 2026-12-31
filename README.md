# AI Resume Screener

Compares a resume with a job description and estimates how relevant it is.

Work in progress.

## Run locally (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

## Test

```powershell
.\.venv\Scripts\python.exe -m pytest
```
