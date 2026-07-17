"""ASGI entrypoint.

Point uvicorn (or `litestar run`) at `app.asgi:app`. The application is fully
assembled by `AppPlugin`, which reads settings from the environment and `.env`.
"""

from litestar import Litestar

from app.plugin import AppPlugin

app = Litestar(plugins=[AppPlugin()])
