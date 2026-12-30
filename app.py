from pathlib import Path
from threading import Lock

from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

from compare import compare
from extract import Draft, Invalid

app = FastAPI(title="Papertrail")
root = Path(__file__).parent
# PyMuPDF must never be used concurrently in a single process.
gate = Lock()


@app.middleware("http")
async def headers(request, call_next):
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    )
    return response


def parse(upload):
    try:
        return Draft(upload.filename or "", upload.file.read(12 * 1024**2 + 1))
    except Invalid as e:
        raise HTTPException(422, str(e)) from e
    except Exception as e:
        raise HTTPException(
            422,
            "Unreadable document. Check the format, encoding and password protection.",
        ) from e


@app.post("/api/compare")
def revision(original: UploadFile, revised: UploadFile):
    with gate:
        return compare(parse(original), parse(revised))


@app.get("/api/demo")
def demo():
    with gate:
        return compare(
            *(
                Draft(p.name, p.read_bytes())
                for p in [
                    root / "examples" / f"{s}.docx" for s in ("Original", "Revised")
                ]
            )
        )


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.mount("/", StaticFiles(directory=root / "static", html=True), name="web")
