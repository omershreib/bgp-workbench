"""Explain observable community tags using public standards and operator policies."""

from functools import lru_cache
import json
from pathlib import Path

RFC = "https://www.rfc-editor.org/rfc/"
ARELION = "https://www.arelion.com/our-network/bgp-routing/bgp-communities"
KNOWN = {
    "65535:0": ("Policy signal", "GRACEFUL_SHUTDOWN asks the receiving network to lower route preference before shutdown.", RFC + "rfc8326.html"),
    "65535:666": ("Policy signal", "BLACKHOLE requests that traffic to this prefix be discarded where the recipient honors the signal.", RFC + "rfc7999.html"),
    "65535:65281": ("Export restriction", "NO_EXPORT limits advertisement to the AS or BGP confederation.", RFC + "rfc1997.html"),
    "65535:65282": ("Export restriction", "NO_ADVERTISE instructs the recipient to withhold this route from all BGP peers.", RFC + "rfc1997.html"),
    "65535:65283": ("Export restriction", "NO_EXPORT_SUBCONFED limits advertisement to the local AS within a confederation.", RFC + "rfc1997.html"),
    "65535:65284": ("Export restriction", "NOPEER asks that the route be withheld from bilateral peers.", RFC + "rfc3765.html"),
    "1299:50": ("Local preference", "Arelion documents a request for local preference 50, its lowest backup preference within AS1299.", ARELION),
    "1299:150": ("Local preference", "Arelion documents a request for local preference 150, its peer-equivalent backup preference.", ARELION),
    "1299:666": ("Policy signal", "Arelion documents this as a global request to discard traffic destined for the prefix.", ARELION),
    "1299:661": ("Policy signal", "Arelion documents this as a request to discard traffic in the region where the prefix is announced.", ARELION),
    "1299:52840": ("Informational", "Arelion uses this tag to indicate the route was learned in Bucharest.", ARELION + "/origin"),
    "1299:55220": ("Informational", "Arelion uses this tag to indicate the route was learned in Vancouver.", ARELION + "/origin"),
}


def load_custom(path):
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("communities.json must be an object keyed by community value.")
    custom = {}
    for code, entry in data.items():
        if (not code or not isinstance(entry, dict)
                or any(not isinstance(entry.get(key), str) or not entry[key].strip()
                       for key in ("category", "remark", "source"))
                or not entry["source"].startswith(("https://", "http://"))):
            raise ValueError(f"Provide category, remark, and a source URL for community {code}.")
        custom[code] = (entry["category"], entry["remark"], entry["source"])
    return custom


def create_decoder(state_dir: Path):
    catalog = {**load_custom(state_dir / "communities.json"), **KNOWN}

    @lru_cache(maxsize=512)
    def decode(raw):
        notes = []
        for code in dict.fromkeys(raw.split()):
            if code in catalog:
                category, remark, source = catalog[code]
            else:
                category, remark, source = "Unknown", "No documented meaning in this catalog.", ""
            notes.append({"code": code, "category": category, "remark": remark, "source": source})
        return notes

    return decode
