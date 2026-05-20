import cloud.database as database
from fastapi import FastAPI
from cloud.routes import ingest, dashboard


def create_app(db_path: str = database._DB_PATH) -> FastAPI:
    database.init_db(db_path)

    app = FastAPI(
        title="Smart Construction Monitor — Cloud API",
        description="Receives edge inference results and serves dashboard data.",
        version="0.1.0",
    )

    # Store db_path on app state so routes read it from request, not a global
    app.state.db_path = db_path

    app.include_router(ingest.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api/dashboard")

    return app


app = create_app()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("cloud.main:app", host="0.0.0.0", port=8000, reload=True)
