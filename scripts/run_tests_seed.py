"""
Small helper to init DB, seed data, and run pytest using the project's venv.
Run with: .\.venv\Scripts\python.exe scripts\run_tests_seed.py
"""
import sys
import subprocess
import os
from pathlib import Path

# Ensure project root is on sys.path so `import app` works when this
# script is executed directly from the scripts/ folder or via venv.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

print("Removing existing billiard.db if present...")
try:
    if os.path.exists("billiard.db"):
        os.remove("billiard.db")
        print("Removed billiard.db")
    else:
        print("No billiard.db found")
except Exception as e:
    print("Failed to remove billiard.db:", e)

print("Initializing DB and seeding...")
try:
    from app.init_db import init_db
    from app.seed import seed_initial_data
    init_db()
    seed_initial_data()
    print("DB created and seeded")
except Exception as e:
    print("Error during init/seed:", e)
    sys.exit(2)

print("Running pytest...")
try:
    # use subprocess so output is visible and exit code is preserved
    rc = subprocess.call([sys.executable, "-m", "pytest", "-q"])
    print(f"pytest exited with code {rc}")
    sys.exit(rc)
except Exception as e:
    print("Error running pytest:", e)
    sys.exit(3)
