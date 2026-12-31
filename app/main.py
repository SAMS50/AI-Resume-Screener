from fastapi import FastAPI

app = FastAPI(
    title="AI Resume Screener",
    description="Estimates how relevant a resume is to a job description.",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
