import os

# Basic configuration loader. Use environment variables for production.
SECRET_KEY = os.environ.get("BILLIARD_SECRET_KEY") or os.environ.get("SECRET_KEY") or "CHANGE_ME_TO_A_LONG_RANDOM_SECRET"
TOKEN_TTL_SECONDS = int(os.environ.get("BILLIARD_TOKEN_TTL_SECONDS") or os.environ.get("TOKEN_TTL_SECONDS") or 60*60*24)

# Branding defaults (can be overridden via DB BrandingSetting)
APP_NAME = os.environ.get("BILLIARD_APP_NAME") or "Billing Billiard"
DEFAULT_PAPER_WIDTH_MM = int(os.environ.get("BILLIARD_PAPER_WIDTH_MM") or 80)
