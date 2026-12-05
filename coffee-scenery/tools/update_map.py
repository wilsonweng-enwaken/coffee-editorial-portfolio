"""Refresh the README map and standalone GeoJSON after adding a story.

Add the story to inspiration/catalog.json and list its ID at the relevant
pin in map-locations.json. Use approximate positions for regional stories.
Run this file with Python 3 from any directory.
"""

import argparse
import html
import json
import re
from pathlib import Path


SCENERY = Path(__file__).resolve().parents[1]
REPO = "https://github.com/wilsonweng-enwaken/coffee-editorial-portfolio"
BEGIN = "<!-- coffee-scenery-map:start -->"
END = "<!-- coffee-scenery-map:end -->"


def map_features(locations, stories):
    features = []
    pinned = set()
    pin_ids = set()
    pin_coordinates = set()
    for location in locations:
        pin_id = location["id"]
        coordinates = tuple(location["coordinates"])
        longitude, latitude = coordinates
        if pin_id in pin_ids or coordinates in pin_coordinates:
            raise ValueError(f"Repeated pin ID or coordinates at {pin_id}")
        if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
            raise ValueError(f"Invalid coordinates at {pin_id}")
        pin_ids.add(pin_id)
        pin_coordinates.add(coordinates)
        story_ids = location["stories"]
        if not story_ids or len(set(story_ids)) != len(story_ids):
            raise ValueError(f"Expected distinct story IDs at {pin_id}")

        links = []
        for story_id in story_ids:
            story = stories[story_id]
            if not re.fullmatch(r"[a-z0-9-]+(?:/[a-z0-9-]+)*", story["repo"]):
                raise ValueError(f"Invalid story path for {story_id}")
            pinned.add(story_id)
            url = f"{REPO}/blob/main/coffee-scenery/{story['repo']}/README.md"
            links.append(f'<a href="{url}" target="_blank" rel="noopener">{html.escape(story["title"])}</a>')

        features.append({
            "type": "Feature",
            "id": pin_id,
            "properties": {
                "title": location["place"],
                "description": html.escape(location["scope"]) + "<br><br>" + "<br>".join(links),
                "marker-color": "#9e472d",
                "marker-size": "medium",
            },
            "geometry": {"type": "Point", "coordinates": list(coordinates)},
        })
    missing = stories.keys() - pinned
    if missing:
        raise ValueError(f"Stories without a map pin: {', '.join(sorted(missing))}")
    return features


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check both published map views without writing.")
    args = parser.parse_args()
    records = json.loads((SCENERY / "inspiration/catalog.json").read_text(encoding="utf-8"))["records"]
    stories = {record["id"]: record for record in records}
    if len(stories) != len(records):
        raise ValueError("Duplicate story ID in inspiration/catalog.json")
    locations = json.loads((SCENERY / "map-locations.json").read_text(encoding="utf-8"))
    features = map_features(locations, stories)
    data = json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=2)
    readme_path = SCENERY / "README.md"
    readme = readme_path.read_text(encoding="utf-8")
    block = f"""{BEGIN}
## Explore the map

Choose a pin to see the place and open its story. Shared pins offer multiple stories. Country and regional pins indicate the area covered.

```geojson
{data}
```

[Open the map on its own](map.geojson) · [Browse stories by title](#stories)
{END}"""
    if readme.count(BEGIN) != 1 or readme.count(END) != 1:
        raise ValueError("Expected one map section in the Coffee Scenery README")
    start = readme.index(BEGIN)
    stop = readme.index(END, start) + len(END)
    outputs = {readme_path: readme[:start] + block + readme[stop:], SCENERY / "map.geojson": data + "\n"}
    for path, content in outputs.items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"{path.name} is out of date. Run update_map.py.")
        else:
            path.write_text(content, encoding="utf-8")
    print(f"{len(features)} pins cover {len(stories)} stories.")


if __name__ == "__main__":
    main()
