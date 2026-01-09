from .database import engine, Base
from . import models  # noqa: F401 (penting supaya model ter-load)

def init_db():
    # Create all tables defined in models (including audit_logs)
    Base.metadata.create_all(bind=engine)
