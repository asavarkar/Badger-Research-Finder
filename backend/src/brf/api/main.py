from fastapi import FastAPI

app = FastAPI(title="Badger Research Finder")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
