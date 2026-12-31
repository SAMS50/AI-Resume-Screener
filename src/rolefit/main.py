from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from rolefit.routes import pages, screening

app = FastAPI(
    title="RoleFit",
    description="Estimates how relevant a resume is to a job description.",
)
app.mount("/static", StaticFiles(directory=pages.STATIC_DIR), name="static")
app.include_router(pages.router)
app.include_router(screening.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
