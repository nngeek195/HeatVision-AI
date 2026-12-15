
import json
import sys
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]

load_dotenv(ROOT / ".env")

QUICKSTART = ROOT / "evaluation/api/temperature-api-quickstart"
sys.path.insert(0, str(QUICKSTART))

from fortyguard import FortyGuardClient

# Load official sample GeoJSON
geojson_path = (
    QUICKSTART / "data/parcel_diridon_san_jose_sample.geojson"
)

with open(geojson_path, "r", encoding="utf-8") as file:
    polygon = json.load(file)

# Initialize client
client = FortyGuardClient()

print("Submitting FortyGuard heatmap request...")

response = client.create_heatmap(
    polygon_aoi=polygon,
    start_date="2024-07-15",
    start_time="14:00",
    filter_type=1,
    granularity=100,
)

activity_id = response.get("activity_id")
result = response.get("result", {})

print("\nActivity ID:", activity_id)
print("Result keys:", list(result.keys()))

# Save the complete response
output_dir = ROOT / "evaluation/api/results"
output_dir.mkdir(parents=True, exist_ok=True)

output_file = output_dir / "first_heatmap.json"

with open(output_file, "w", encoding="utf-8") as file:
    json.dump(response, file, indent=2, default=str)

print("\nResponse saved to:", output_file)

# Display temperature statistics
stats = result.get("stats_data", {})

print("\nTemperature statistics:")

for key, value in stats.items():
    print(f"{key}: {value}")

# Display map information
map_data = result.get("map_data", {})
features = map_data.get("features", [])

print("\nNumber of temperature tiles:", len(features))

if features:
    first_tile = features[0].get("properties", {})
    print("First tile:", first_tile)

print("\nFirst heatmap test completed.")
