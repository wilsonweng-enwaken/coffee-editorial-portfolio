"""Refresh the README preview, clickable map, and GeoJSON after adding a story.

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
WEB_ATLAS = "https://enwaken-studio.wilson9272.chatgpt.site/"
# The CDN serves the standalone map as SVG so browsers can follow its links.
MAP_URL = (
    "https://cdn.jsdelivr.net/gh/wilsonweng-enwaken/coffee-editorial-portfolio@main"
    "/coffee-scenery/story-map.svg"
)
DIRECT_MAP_URL = (
    "https://raw.githubusercontent.com/wilsonweng-enwaken/coffee-editorial-portfolio/main"
    "/coffee-scenery/story-map.svg"
)
BEGIN = "<!-- coffee-scenery-map:start -->"
END = "<!-- coffee-scenery-map:end -->"

# Keep labels clear of neighboring pins at a world-map scale.
LABEL_OFFSETS = {
    "new-york": (-21, -45),
    "madrid": (-15, 20),
    "st-margrethen": (-29, -22),
    "united-arab-emirates": (14, 8),
    "south-india": (-13, 45),
    "vietnam": (14, 20),
    "naples": (-28, 61),
    "sarajevo": (65, -5),
    "thessaloniki": (18, 34),
    "turkiye": (37, 5),
    "vienna": (40, -15),
    "lisbon-kiosks": (-20, -25),
    "varberg": (54, -13),
    "ethiopia": (-15, 6),
    "costa-rica": (-17, 6),
    "boquete": (-18, 27),
    "singapore": (35, 6),
    "yogyakarta-tugu": (15, 18),
    "little-havana": (21, -3),
    "xochimilco-cuemanco": (-18, 9),
    "new-orleans": (-16, -35),
    "kona": (18, -32),
    "hamburg": (-24, -24),
    "buenos-aires": (-13, 10),
    "calarca": (20, 14),
    "richmond-virginia": (16, -11),
}


def story_url(story):
    return f"{REPO}/blob/main/coffee-scenery/{story['repo']}/README.md"


def project(lon, lat):
    return 40 + (lon + 180) * 1040 / 360, 114 + (84 - lat) * 416 / 144


def draw_world():
    land = json.loads((SCENERY / "tools/map-land.json").read_text(encoding="utf-8"))
    rings = []
    for polygon in land:
        for ring in polygon:
            points = "L".join(f"{x:.1f},{y:.1f}" for x, y in (project(*point) for point in ring))
            rings.append("M" + points + "Z")
    graticule = []
    for lon in range(-150, 180, 30):
        x, _ = project(lon, 0)
        graticule.append(f"M{x:.1f},114V530")
    for lat in range(-30, 70, 30):
        _, y = project(0, lat)
        graticule.append(f"M40,{y:.1f}H1080")
    return (
        f'<g clip-path="url(#frame)"><rect x="40" y="114" width="1040" height="416" fill="#e7eeed"/>'
        f'<path d="{"".join(graticule)}" stroke="#ccd9d6" stroke-width="1" fill="none"/>'
        f'<path d="{"".join(rings)}" fill="#d7d8bf" stroke="#bfc2a6" stroke-width=".65" fill-rule="evenodd"/></g>'
    )


def draw_map(locations, stories):
    escape = html.escape
    shared = [place for place in locations if len(place["stories"]) > 1]
    height = 574 + sum(50 + 33 * len(place["stories"]) for place in shared)
    pieces = [f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1120 {height}" width="1120" height="{height}" role="group" aria-labelledby="map-title map-desc">
<title id="map-title">Coffee Scenery world map</title>
<desc id="map-desc">Locations include broad regions. Select a marked place or its label to open a story. Shared pins lead to a list of stories below the map.</desc>
<defs><clipPath id="frame"><rect x="40" y="114" width="1040" height="416" rx="10"/></clipPath></defs>
<style>
  text {{font-family:system-ui,sans-serif;fill:#1d302a}}
  a {{cursor:pointer}}
  .place {{font-weight:650;font-size:14px;paint-order:stroke;stroke:#eef1e8;stroke-width:4px;stroke-linejoin:round}}
  .dot {{fill:#a33f2b;stroke:#fff9f2;stroke-width:2px}}
  a:hover .dot,a:focus .dot {{fill:#412e79;stroke-width:3px}}
  a:hover .place,a:focus .place {{fill:#762b1a;text-decoration:underline}}
  .story-link {{fill:#7c301f;text-decoration:underline;font-size:17px}}
  .card.section-highlight:target .card-bg {{stroke:#a33f2b;stroke-width:3px}}
  a:hover .story-link,a:focus .story-link {{fill:#412e79}}
  .detail {{font-size:16px;fill:#394840}}
  .credit {{font-size:13px;fill:#52635a}}
</style>
<rect width="1120" height="{height}" fill="#f6f4ea"/>
<text x="40" y="55" font-size="40" font-weight="700" style="font-family:Georgia,serif">Coffee Scenery</text>
<text class="detail" x="42" y="88">Select a place to read its story.</text>
{draw_world()}
''']
    # Keep the full place name in the accessible label and use the short label on the map.
    for place in locations:
        pin_id = place["id"]
        x, y = project(*place["coordinates"])
        dx, dy = LABEL_OFFSETS.get(pin_id, (12, -9))
        anchor = "end" if dx < 0 else "start"
        # Keep two nearby geographic centers distinct. Both labels are clickable.
        close_pair = pin_id in ("costa-rica", "boquete")
        hit, dot = (3, 2.45) if close_pair else (7, 6)
        end_x = x + dx + (3 if dx < 0 else -3)
        leader = (f'<path d="M{x:.1f},{y:.1f} L{end_x:.1f},{y+dy-5:.1f}" stroke="#a33f2b" '
                  'stroke-opacity=".65" fill="none" pointer-events="none"/>' if abs(dx) > 14 or abs(dy) > 12 else "")
        dot_style = ' style="stroke-width:1"' if close_pair else ""
        group = place["stories"]
        destination = story_url(stories[group[0]]) if len(group) == 1 else f"#stories-{pin_id}"
        label = "Xochimilco" if pin_id == "xochimilco-cuemanco" else place.get("label") or place["place"]
        title = stories[group[0]]["title"] if len(group) == 1 else f"{len(group)} stories"
        description = escape(place["place"] + " · " + title, quote=True)
        pieces.append(
            f'<a href="{destination}" aria-label="{description}"><title>{description}</title>'
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{hit}" fill="transparent"/>{leader}'
            f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="{dot}"{dot_style}/>'
            f'<text class="place" x="{x+dx:.1f}" y="{y+dy:.1f}" text-anchor="{anchor}">{escape(label)}</text></a>'
        )
    pieces.append('<text class="credit" x="42" y="555">Regional pins are approximate. Land outlines from Natural Earth.</text>')
    card_y = 574
    for place in shared:
        inset = 50 + 33 * len(place["stories"])
        pieces.append(
            f'<g class="card section-highlight" id="stories-{place["id"]}">'
            f'<rect class="card-bg" x="40" y="{card_y}" width="1040" height="{inset-18}" rx="8" fill="#ede9db"/>'
            f'<text x="58" y="{card_y+26}" font-size="17" font-weight="700">{escape(place["place"])}</text>'
        )
        for index, story_id in enumerate(place["stories"]):
            story = stories[story_id]
            pieces.append(
                f'<a href="{story_url(story)}"><text class="story-link" x="58" y="{card_y+54+index*28}">'
                f'{escape(story["title"])}</text></a>'
            )
        pieces.append("</g>")
        card_y += inset
    pieces.append("</svg>")
    return "\n".join(pieces) + "\n"


def map_features(locations, stories):
    features = []
    pinned = set()
    pin_ids = set()
    pin_coordinates = set()
    for location in locations:
        pin_id = location["id"]
        coordinates = tuple(location["coordinates"])
        longitude, latitude = coordinates
        if not re.fullmatch(r"[a-z0-9-]+", pin_id):
            raise ValueError(f"Invalid map pin ID {pin_id}")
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
            url = story_url(story)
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
    parser.add_argument("--check", action="store_true", help="Check the published map files without writing.")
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

**[Explore Coffee Scenery on the web]({WEB_ATLAS}?series=scenery)** · [Both coffee series]({WEB_ATLAS}?series=coffee) · [Stories by title](#stories)

Zoom into a region or country and select a label to read the story.

[Interactive map (SVG)]({MAP_URL}) · [Raw SVG]({DIRECT_MAP_URL})

<details>
<summary>Preview the world map</summary>

[![Coffee Scenery locations around the world. Open the lightweight map.](story-map.svg)]({MAP_URL})

</details>
{END}"""
    if readme.count(BEGIN) != 1 or readme.count(END) != 1:
        raise ValueError("Expected one map section in the Coffee Scenery README")
    start = readme.index(BEGIN)
    stop = readme.index(END, start) + len(END)
    outputs = {
        readme_path: readme[:start] + block + readme[stop:],
        SCENERY / "map.geojson": data + "\n",
        SCENERY / "story-map.svg": draw_map(locations, stories),
    }
    for path, content in outputs.items():
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"{path.name} is out of date. Run update_map.py.")
        else:
            path.write_text(content, encoding="utf-8")
    print(f"{len(features)} pins cover {len(stories)} stories.")


if __name__ == "__main__":
    main()
