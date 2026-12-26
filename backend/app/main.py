from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, closing

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.analysis.runner import AnalysisRunner, worker_command
from app.api import analysis, collections, fl_studio, health, imports, kits, samples
from app.db.database import connect, migrate
from app.ingest.folder_watch import FolderWatch
from app.ingest.runner import ImportRunner
from app.search.descriptions import DescriptionReader
from app.search.similar import SoundVectors
from app.settings import analysis_enabled, database_path, model_dir


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    with closing(connect(database_path())) as connection:
        migrate(connection)
    analyzer = AnalysisRunner(database_path(), worker_command(database_path(), model_dir()))
    if not analysis_enabled():
        analyzer.pause()
    importer = ImportRunner(database_path(), on_end=analyzer.sounds_added)
    analyzer.sounds_added()
    importer.resume_interrupted()
    watch = FolderWatch(database_path(), importer, on_new_sounds=analyzer.sounds_added)
    watch.start()
    app.state.analysis_runner = analyzer
    app.state.import_runner = importer
    app.state.sound_vectors = SoundVectors()
    app.state.description_reader = DescriptionReader(model_dir())
    yield
    # These go first, because their end would start the analysis again.
    watch.close()
    importer.close()
    analyzer.close()


app = FastAPI(title="Klank", lifespan=lifespan)
# Without this, a website could point its own domain at this computer and read the library.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
# The desktop app's window has its own address, so the browser engine needs this permission.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://tauri.localhost"],
    allow_methods=["DELETE", "GET", "PATCH", "POST", "PUT"],
    allow_headers=["Content-Type"],
)
app.include_router(health.router, prefix="/api")
app.include_router(samples.router, prefix="/api")
app.include_router(imports.router, prefix="/api")
app.include_router(collections.router, prefix="/api")
app.include_router(kits.router, prefix="/api")
app.include_router(analysis.router, prefix="/api")
app.include_router(fl_studio.router, prefix="/api")
