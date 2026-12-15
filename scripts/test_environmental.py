
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

QUICKSTART = ROOT / "evaluation/api/temperature-api-quickstart"
sys.path.insert(0, str(QUICKSTART))

from fortyguard import FortyGuardClient

client = FortyGuardClient()

# San Jose sample coordinates
latitude = 37.3304
longitude = -121.9000

# Average temperature from our previous heatmap test
temperature = 27.35815

print("Submitting environmental parameters request...")

response = client.environmental_parameters(
    latitude=latitude,
    longitude=longitude,
    temperature=temperature,
    start_date="2024-07-15",
    start_time="12:00",
    end_date="2024-07-15",
    end_time="15:00",
    filter_type=2,
)

result = response["result"]

print("\nActivity ID:", response.get("activity_id"))

# Metadata
print("\nMetadata:")
print(json.dumps(result.get("metadata", {}), indent=2))

# Environmental parameters
locations = result.get("locations", [])

if locations:
    location = locations[0]

    print("\nLocation:")
    print("Latitude:", location.get("lat"))
    print("Longitude:", location.get("lon"))
    print("Elevation:", location.get("elevation"))

    print("\nEnvironmental parameters:")

    for key, value in location.get("parameters", {}).items():
        print(f"{key}: {value}")

    print("\nSolar irradiance:")
    print(json.dumps(
        location.get("solar_irradiance", {}),
        indent=2
    ))

# Save response
output_dir = ROOT / "evaluation/api/results"
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "environmental_parameters.json"

with open(output_file, "w", encoding="utf-8") as file:
    json.dump(response, file, indent=2, default=str)

print("\nResponse saved to:", output_file)
print("\nEnvironmental parameters test completed.")
