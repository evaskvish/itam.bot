from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from itam.main import app

app.add_middleware(GZipMiddleware, minimum_size=1024)
app.mount("/", StaticFiles(directory="dist", html=True), name="frontend")
