from fastapi import FastAPI

app = FastAPI(
    title="Raly API",
    description="Research discovery and paper review API",
    version="0.1.0",
)


@app.get("/health")
def health():
    return {"status": "ok", "service": "raly-api"}


@app.get("/api/v1")
def api_root():
    return {"service": "Raly", "version": "v1"}
