from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from backend.app.db.session import engine
from backend.app.api.v1.routes import applicants
from backend.app.api.v1.routes import applications
from backend.app.api.v1.routes import documents
from backend.app.api.v1.routes import verification
from backend.app.api.v1.routes import reviews
from backend.app.api.v1.routes import assistant
from backend.app.api.v1.routes import auth
from backend.app.api.v1.routes import users

app = FastAPI(
    title="Loan Document Review Assistant",
    description="AI-assisted loan document verification system",
    version="1.0.0",
)


# Register API routers
app.include_router(applicants.router, prefix="/api/v1")
app.include_router(applications.router, prefix="/api/v1")
app.include_router(documents.router, prefix="/api/v1")
app.include_router(
    verification.router,
    prefix="/api/v1",
)
app.include_router(reviews.router, prefix="/api/v1")
app.include_router(assistant.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")

@app.get("/")
def root():
    return {
        "message": "Loan Document Review Assistant API is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }


@app.get("/health/database")
def database_health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected"
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )
