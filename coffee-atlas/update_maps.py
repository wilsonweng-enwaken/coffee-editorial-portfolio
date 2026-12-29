
"""Refresh the Coffee Atlas and the Room for Coffee maps from the two catalogs."""

import argparse
import html
import importlib.util
import json
from math import hypot
from pathlib import Path
import re


PORTFOLIO = Path(__file__).resolve().parents[1]
OWNER = "wilsonweng-enwaken"
PORTFOLIO_URL = f"https://github.com/{OWNER}/coffee-editorial-portfolio"
ROOM_URL = f"https://github.com/{OWNER}/room-for-coffee"
ATLAS_MAP = f"https://cdn.jsdelivr.net/gh/{OWNER}/coffee-editorial-portfolio@main/coffee-atlas/story-map.svg"
DIRECT_ATLAS_MAP = f"https://raw.githubusercontent.com/{OWNER}/coffee-editorial-portfolio/main/coffee-atlas/story-map.svg"
SCENERY = "Coffee Scenery"
ROOM = "Room for Coffee"
MAP_X_MIN, MAP_X_MAX = 46, 1074
MAP_Y_MIN, MAP_Y_MAX = 120, 522
COLORS = {SCENERY: "#275d4d", ROOM: "#9d4133"}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def story_catalog(room_root):
    room_catalog = read_json(room_root / "locations.json")
    room_stories = {}
    room_locations = []
    for entry in room_catalog:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", entry["id"]):
            raise ValueError(f"Invalid room story ID {entry['id']!r}")
        if entry["gallery"] != f"stories/{entry['id']}/README.md":
            raise ValueError(f"Unexpected gallery path for {entry['id']}")
        if entry["id"] in room_stories or not (room_root / entry["gallery"]).is_file():
            raise ValueError(f"Duplicate room ID or missing gallery for {entry['id']}")
        room_stories[entry["id"]] = {**entry, "url": f"{ROOM_URL}/blob/main/{entry['gallery']}"}
        room_locations.append(
            {"id": "room-" + entry["id"], "place": entry["place"], "label": entry["label"],
             "scope": f"Site marker. Location source: {entry['location_source']}",
             "coordinates": entry["coordinates"], "stories": [entry["id"]], "series": ROOM}
        )
    scenery_stories = {}
    for entry in read_json(PORTFOLIO / "coffee-scenery/inspiration/catalog.json")["records"]:
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", entry["id"]):
            raise ValueError(f"Invalid Coffee Scenery ID {entry['id']!r}")
        if entry["id"].startswith("room-") and entry["id"][5:] in room_stories:
            raise ValueError(f"Duplicate web story ID {entry['id']}")
        if entry["id"] in scenery_stories:
            raise ValueError(f"Duplicate Coffee Scenery ID {entry['id']}")
        scenery_stories[entry["id"]] = {**entry, "url": f"{PORTFOLIO_URL}/blob/main/coffee-scenery/{entry['repo']}/README.md"}
    scenery_locations = read_json(PORTFOLIO / "coffee-scenery/map-locations.json")
    scenery_locations = [dict(entry, series=SCENERY) for entry in scenery_locations]
    return {ROOM: room_stories, SCENERY: scenery_stories}, room_locations, scenery_locations


def map_base():
    spec = importlib.util.spec_from_file_location("scenery_world_map", PORTFOLIO / "coffee-scenery/tools/update_map.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    return base


def label_boxes(locations, points):
    """Choose a free label position without moving the geographic point."""
    occupied = [(x - 7, y - 7, x + 7, y + 7) for x, y in points]
    # Give the crowded European cluster two staggered columns on the combined map.
    # Reserve their space before placing other labels. Geographic points stay fixed.
    preferred = {}
    if len({p["series"] for p in locations}) > 1:
        for i, key in enumerate(("varberg", "hamburg", "room-les-deux-magots", "st-margrethen",
                                 "room-caffe-florian", "naples", "lisbon-kiosks", "room-a-brasileira")):
            preferred[key] = (550 if i < 5 else 514, 131 + i * 23, True)
        for i, key in enumerate(("muonio", "room-cafe-aalto", "vienna", "sarajevo", "thessaloniki", "turkiye")):
            preferred[key] = (688, 136 + i * 25, False)
        preferred.update({
            "new-orleans": (248, 230, True), "richmond-virginia": (277, 256, True),
            "little-havana": (289, 280, True), "xochimilco-cuemanco": (251, 305, True),
            "new-york": (366, 220, False), "room-paley-park": (271, 206, True), "costa-rica": (264, 334, True),
            "boquete": (324, 361, True), "calarca": (364, 358, False),
            "room-indian-coffee-house": (772, 387, True), "hamburg": (543, 154, True),
            "room-a-brasileira": (523, 282, True), "naples": (565, 312, True),
            "lisbon-kiosks": (514, 252, True),
            "room-caffe-florian": (538, 223, True), "madrid": (558, 264, False),
            "united-arab-emirates": (697, 287, True), "ethiopia": (652, 331, True),
            "room-salon-de-the-rond": (974, 212, True), "aichi": (943, 249, True),
            "south-india": (705, 353, True), "vietnam": (891, 322, False),
            "hong-kong": (916, 274, False), "room-lan-fong-yuen": (916, 298, False), "kona": (69, 388, False),
        })
    boxes = [None] * len(locations)
    for index in sorted(range(len(locations)), key=lambda i: locations[i]["id"] not in preferred):
        location = locations[index]
        x, y = points[index]
        label = location.get("label") or location["place"]
        if len(label) > 30 and "," in label:
            label = label.split(",", 1)[0]
        if preferred and location["id"] == "new-york":
            label = "Anthora · New York"
        label_width = max(48, 16 + len(label) * 7.7)
        if preferred and location["id"] == "room-caffe-florian":
            label_width = 178
        if preferred and location["id"] == "xochimilco-cuemanco":
            label, label_width = "Xochimilco", 106
        if preferred and location["id"] == "lisbon-kiosks":
            label = "Lisbon kiosks"
            label_width = 136
        if preferred and len(label) <= 12:
            label_width += 10
        if location["id"] in preferred:
            tx, ty, align_right = preferred[location["id"]]
            x0 = tx - label_width if align_right else tx
            trial = x0, ty - 10, x0 + label_width, ty + 10
            if (MAP_X_MIN <= x0 and x0 + label_width <= MAP_X_MAX
                    and all(trial[2] + 3 <= a or trial[0] - 3 >= c or trial[3] + 3 <= b or trial[1] - 3 >= d
                            for a, b, c, d in occupied)):
                occupied.append(trial)
                boxes[index] = label, trial
                continue
        candidates = []
        distances = (13, 29, 52, 75, 108, 142)
        offsets = (0, -19, 19, -39, 39, -59, 59, -79, 79, -99, 99)
        # Keep the existing layout when possible, then try the gaps between rows.
        options = [(distance, offsets) for distance in distances]
        options.extend((distance, range(-100, 101)) for distance in distances)
        # In a dense cluster, try one more band before giving up on a label.
        options.extend((distance, [v for k in range(101, 151) for v in (-k,k)]) for distance in distances)
        # Use the margins for long labels if the central European cluster is full.
        options.extend((distance, range(-165, 166)) for distance in (165, 185, 210, 235, 260))
        for distance, vertical_offsets in options:
            for delta_y in vertical_offsets:
                for left in (False, True):
                    label_x = x - distance - label_width if left else x + distance
                    label_y = y + delta_y - 10
                    box = (label_x, label_y, label_x + label_width, label_y + 20)
                    fits = MAP_X_MIN <= box[0] and box[2] <= MAP_X_MAX and MAP_Y_MIN <= box[1] and box[3] <= MAP_Y_MAX
                    avoids = all(box[2] + 3 <= a or box[0] - 3 >= c or box[3] + 3 <= b or box[1] - 3 >= d
                                 for a, b, c, d in occupied)
                    if fits and avoids:
                        candidates.append((distance + abs(delta_y) * 1.15, box))
            if candidates:
                break
        if not candidates:
            raise ValueError(f"No readable label position for {location['place']}")
        _, box = min(candidates)
        occupied.append(box)
        boxes[index] = label, box
    return boxes


def marker(x, y, series):
    fill = COLORS[series]
    if series == ROOM:
        return f'<rect class="marker" x="{x-5:.1f}" y="{y-5:.1f}" width="10" height="10" rx="1" fill="{fill}"/>'
    return f'<circle class="marker" cx="{x:.1f}" cy="{y:.1f}" r="5.5" fill="{fill}"/>'


def linked_pin(pin, point, box_data, stories, radius, combined):
    label, (left, top, right, _) = box_data
    x, y = point
    color = COLORS[pin["series"]]
    targets = [stories[pin["series"]][identifier] for identifier in pin["stories"]]
    href = targets[0]["url"] if len(targets) == 1 else f"#stories-{pin['id']}"
    titles = " · ".join(item["title"] for item in targets)
    name = f"{pin['place']} · {pin['series']} · {titles}"
    end_x = left if x < left else right
    pointer = ' pointer-events="none"' if combined else ""
    symbol = marker(x, y, pin["series"])
    if pin["series"] == SCENERY and radius < 5.5:
        symbol = f'<circle class="marker" cx="{x:.1f}" cy="{y:.1f}" r="{max(1, radius - .6):.1f}" fill="{color}" style="stroke-width:1"/>'
    return (
        f'<a href="{html.escape(href, quote=True)}" aria-label="{html.escape(name, quote=True)}">'
        f'<title>{html.escape(name)}{"" if pin["series"] == SCENERY and name.endswith(("?", "!", ".")) else "."} {html.escape(pin["scope"])}</title>'
        f'<path d="M{x:.1f},{y:.1f}L{end_x:.1f},{top+10:.1f}" stroke="{color}" stroke-width="1" opacity=".6"{pointer}/>'
        f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius:.1f}" fill="transparent"/>'
        f'{symbol}'
        f'<rect class="label" x="{left:.1f}" y="{top:.1f}" width="{right-left:.1f}" height="20" rx="4" stroke="{color}"/>'
        f'<text class="caption" x="{left+8:.1f}" y="{top+14.2:.1f}" fill="{color}">{html.escape(label)}</text></a>'
    )


def draw_map(title, locations, stories, base):
    combined = len(stories) > 1
    ids = [pin["id"] for pin in locations]
    for pin in locations:
        lon, lat = pin["coordinates"]
        if not (-180 <= lon <= 180 and -60 <= lat <= 84 and pin["stories"]):
            raise ValueError(f"Invalid coordinates or stories for {pin['id']}")
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate location IDs")
    for category in stories:
        mapped = {story for pin in locations if pin["series"] == category for story in pin["stories"]}
        if mapped != set(stories[category]):
            raise ValueError(f"Missing or unknown map stories for {category}")
    points = [base.project(*pin["coordinates"]) for pin in locations]
    # The two stories in each of Lisbon, New York and Hong Kong share a pixel at world scale. Keep the endpoints separately clickable.
    if combined:
        points = [(x - 6.5 if pin["id"] in ("lisbon-kiosks", "room-paley-park") else x + 6.5 if pin["id"] in ("room-a-brasileira", "new-york") else x,
                   y + (6.5 if pin["id"] == "room-lan-fong-yuen" else -6.5 if pin["id"] == "hong-kong" else 0))
                  for pin, (x, y) in zip(locations, points)]
    boxes = label_boxes(locations, points)
    shared = [pin for pin in locations if len(pin["stories"]) > 1]
    height = 566 + sum(39 + 28 * len(pin["stories"]) for pin in shared)
    subtitle = "Select a marker or label to open its story. Broad locations use representative positions."
    if combined:
        subtitle += ' Nearby markers are offset in Lisbon, New York and Hong Kong.'
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1120" height="{height}" viewBox="0 0 1120 {height}" role="group" aria-labelledby="map-title map-desc">',
        f'<title id="map-title">{html.escape(title)}</title>',
        f'<desc id="map-desc">{subtitle} Circles show Coffee Scenery. Squares show Room for Coffee.</desc>',
        '<defs><clipPath id="frame"><rect x="40" y="114" width="1040" height="416" rx="8"/></clipPath></defs>',
        """<style>
        text {font-family: system-ui, sans-serif}
        .masthead {font-family: Georgia, serif; font-size: 46px; fill: #1d342c}
        .caption {font-size: 13.5px; font-weight: 650; pointer-events: none}
        .label {fill: #fbf8ee; stroke-width: .8}
        .marker {stroke: #fff9eb; stroke-width: 1.6}
        #only-room:target ~ .scenery-layer, #only-scenery:target ~ .room-layer {display: none}
        .filter rect {fill: #fbf8ee; stroke: #6b837a; stroke-width: 1}
        .filter text {fill: #274139; font-size: 13px; font-weight: 650}
        .filter:focus rect, .filter:hover rect {stroke: #1d342c; stroke-width: 2.4}
        .filter.both rect,
        #only-scenery:target ~ .filters .scenery rect,
        #only-room:target ~ .filters .room rect {fill: #284a3e}
        .filter.both text,
        #only-scenery:target ~ .filters .scenery text,
        #only-room:target ~ .filters .room text {fill: #fff}
        #only-room:target ~ .filters .both rect, #only-scenery:target ~ .filters .both rect {fill: #fbf8ee}
        #only-room:target ~ .filters .both text, #only-scenery:target ~ .filters .both text {fill: #274139}
        a {cursor: pointer}
        a:hover .label, a:focus .label {fill: #fff; stroke-width: 2.4}
        a:hover .caption, a:focus .caption, .choice:hover text, .choice:focus text {text-decoration: underline}
        </style>""",
        f'<rect width="1120" height="{height}" fill="#f7f1e4"/>',
        f'<text class="masthead" x="40" y="64">{html.escape(title)}</text>',
        f'<text x="41" y="92" fill="#435b51" font-size="14">{subtitle}</text>',
        '<path d="M40,105H1080" stroke="#aabbad"/>',
    ]
    if combined:
        out.append('<g id="both"/><g id="only-scenery"/><g id="only-room"/>')
        out.append('<g class="filters" aria-label="Show stories by series">')
        for fragment, kind, label, x, width in (
            ("both", "both", "Both", 721, 60),
            ("only-scenery", "scenery", SCENERY, 790, 139),
            ("only-room", "room", ROOM, 938, 142),
        ):
            out.append(f'<a class="filter {kind}" href="#{fragment}" aria-label="Show {label}">'
                       f'<rect x="{x}" y="42" width="{width}" height="29" rx="5"/>')
            if kind != "both":
                out.append(marker(x + 15, 56.5, label))
            text_x = x + (30 if kind == "both" else 27)
            anchor = ' text-anchor="middle"' if kind == "both" else ""
            out.append(f'<text x="{text_x}" y="61"{anchor}>{label}</text></a>')
        out.append("</g>")
    else:
        out.extend([marker(916, 62, ROOM), f'<text x="929" y="67" fill="{COLORS[ROOM]}" font-size="14" font-weight="650">{ROOM}</text>'])
    out.append(base.draw_world())
    for category in stories:
        layer = "room-layer" if category == ROOM else "scenery-layer"
        out.append(f'<g class="{layer}">')
        for i, (pin, point, box) in enumerate(zip(locations, points, boxes)):
            if pin["series"] == category:
                x, y = point
                nearest = min((hypot(x - a, y - b) for j, (a, b) in enumerate(points) if j != i), default=28)
                out.append(linked_pin(pin, point, box, stories, min(14, nearest / 2), combined))
        out.append("</g>")
    out.append('<text x="42" y="552" fill="#435b51" font-size="11">Land outlines · Natural Earth</text>')
    y = 566
    for pin in shared:
        layer = "room-layer" if pin["series"] == ROOM else "scenery-layer"
        out.append(f'<g class="{layer}" id="stories-{pin["id"]}"><rect x="40" y="{y}" width="1040" height="{30+28*len(pin["stories"])}" rx="5" fill="#e6ebd9"/>')
        out.append(f'<text x="54" y="{y+22}" font-size="15" fill="#284a3e" font-weight="700">{html.escape(pin["place"])}</text>')
        for index, story_id in enumerate(pin["stories"]):
            story = stories[pin["series"]][story_id]
            out.append(f'<a class="choice" href="{html.escape(story["url"], quote=True)}"><text x="54" y="{y+47+28*index}" font-size="15" fill="#275d4d">{html.escape(story["title"])}</text></a>')
        y += 39 + 28 * len(pin["stories"])
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def story_index(stories, category, web_atlas, relative=False):
    """Use catalog IDs for web pages and keep a separate link to the original gallery."""
    rows = []
    for entry in stories[category].values():
        href = entry["gallery"] if relative else entry["url"]
        title = f"{entry['episode']} · {entry['title']}" if category == ROOM else entry["title"]
        slug = ("room-" if category == ROOM else "") + entry["id"]
        if entry.get("studio_available", True) is False:
            rows.append(f"- **{entry['place']}** · [{title}]({href})")
            continue
        rows.append(f"- **{entry['place']}** · [{title}]({web_atlas}stories/{slug}/) · [GitHub]({href})")
    return "\n".join(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--room-root", required=True, type=Path, help="Working copy of the Room for Coffee repository")
    parser.add_argument("--check", action="store_true", help="Compare the outputs without writing files")
    args = parser.parse_args()
    room_root = args.room_root
    stories, room_pins, scenery_pins = story_catalog(room_root)
    base = map_base()
    web = base.WEB_ATLAS
    room_only = {ROOM: stories[ROOM]}
    room_readme = room_root / "README.md"
    room_text = room_readme.read_text(encoding="utf-8")
    start = "<!-- room-story-index:start -->"
    end = "<!-- room-story-index:end -->"
    if room_text.count(start) != 1 or room_text.count(end) != 1:
        raise ValueError("Room for Coffee README must contain one story-index block")
    room_index = f"{start}\n## Stories\n\n{story_index(room_only, ROOM, web, relative=True)}\n{end}"
    room_text = room_text[:room_text.index(start)] + room_index + room_text[room_text.index(end)+len(end):]
    outputs = {
        room_readme: room_text,
        room_root / "story-map.svg": draw_map("Room for Coffee", room_pins, room_only, base),
        PORTFOLIO / "coffee-atlas/story-map.svg": draw_map("Coffee Atlas", scenery_pins + room_pins, stories, base),
        PORTFOLIO / "coffee-atlas/README.md": (
            "# Coffee Atlas\n\nCoffee stories about the places, rituals and rooms people share.\n\n"
            f"**[Open the Enwaken Studio atlas]({web})** · English / 中文\n\n"
            f"Explore [art locations]({web}?series=art) and [Bible studies]({web}bible/) alongside stories of coffee and architecture.\n\n"
            f"[Both coffee series]({web}?series=coffee) · [Coffee Scenery]({web}?series=scenery) · [Room for Coffee]({web}?series=room)\n\n"
            "Zoom into a region or country and select a label to read the story. "
            "Regional stories use representative locations.\n\n"
            "[Coffee Scenery stories](#coffee-scenery) · [Room for Coffee stories](#room-for-coffee) · "
            f"[Interactive map (SVG)]({ATLAS_MAP}) · [Raw SVG]({DIRECT_ATLAS_MAP})\n\n"
            "<details>\n<summary>Preview the world map</summary>\n\n"
            f"[![Coffee Scenery and Room for Coffee locations. Open the lightweight map.](story-map.svg)]({ATLAS_MAP})\n\n"
            "Green circles mark Coffee Scenery and terracotta squares mark Room for Coffee.\n\n</details>\n\n"
            f"## Coffee Scenery\n\n[Series archive](../coffee-scenery/README.md)\n\n{story_index(stories, SCENERY, web)}\n\n"
            f"## Room for Coffee\n\n[Series archive]({ROOM_URL})\n\n{story_index(stories, ROOM, web)}\n"
        ),
    }
    for path, content in outputs.items():
        if args.check:
            if path.read_text(encoding="utf-8") != content:
                raise SystemExit(f"{path}: generated map or index is out of date")
        else:
            path.write_text(content, encoding="utf-8")
    print(f"{len(room_pins)} Room for Coffee locations. {len(room_pins) + len(scenery_pins)} atlas locations for {sum(map(len, stories.values()))} stories.")


if __name__ == "__main__":
    main()
