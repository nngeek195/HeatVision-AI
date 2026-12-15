
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

# Import the official FortyGuard quickstart client
QUICKSTART = ROOT / "evaluation" / "api" / "temperature-api-quickstart"
sys.path.insert(0, str(QUICKSTART))

from fortyguard import FortyGuardClient

if not os.getenv("FORTYGUARD_API_KEY"):
    raise RuntimeError("FORTYGUARD_API_KEY is missing from .env")

client = FortyGuardClient()

print("Connected to FortyGuard API client.")
print("Checking API usage...")

result = client.fetch_api_key_usage()

print("\nAPI usage response:")
print(json.dumps(result, indent=2, default=str))
