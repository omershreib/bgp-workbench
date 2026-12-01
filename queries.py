"""Validate query definitions and translate them to BGPReader arguments."""

from datetime import datetime, timedelta, timezone
from ipaddress import ip_network
import re


UTC = timezone.utc
PROJECTS = {"routeviews", "ris"}
LIVE_PROJECTS = {"ris-live"}


def utc_now():
    return datetime.now(UTC).replace(microsecond=0)


def utc_text(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def parse_utc(raw):
    try:
        value = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        value = value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
        if not 1970 <= value.year <= 2105:
            raise ValueError()
        return value.replace(microsecond=0)
    except (AttributeError, ValueError, OverflowError):
        raise ValueError("Enter a valid UTC date and time.") from None


def tokens(raw, label, limit, *, unique=True):
    if not isinstance(raw, str):
        raise ValueError(f"{label} must be text.")
    values = re.findall(r"[^,\s]+", raw)
    if unique:
        values = list(dict.fromkeys(values))
    if len(values) > limit:
        raise ValueError(f"Enter up to {limit} {label.lower()}.")
    return values


def bounded_int(value, minimum, maximum, label):
    if not isinstance(value, (int, str)) or isinstance(value, bool):
        raise ValueError(f"{label} must be a whole number.")
    try:
        value = int(value)
    except ValueError:
        raise ValueError(f"{label} must be a whole number.") from None
    if not minimum <= value <= maximum:
        raise ValueError(f"{label} must be between {minimum:,} and {maximum:,}.")
    return value


def validate(raw):
    if not isinstance(raw, dict):
        raise ValueError("Expected query settings.")
    mode = raw.get("mode", "relative")
    live = mode == "live"
    prefixes = []
    for entry in tokens(raw.get("prefixes", ""), "Prefixes", 100):
        try:
            if "/" not in entry or not entry.rsplit("/", 1)[1].isascii() or not entry.rsplit("/", 1)[1].isdigit():
                raise ValueError()
            prefixes.append(str(ip_network(entry, strict=True)))
        except ValueError:
            raise ValueError(f"{entry} must be a network CIDR, such as 1.1.1.0/24.") from None

    collectors = tokens(raw.get("collectors", ""), "Collectors", 50)
    if live:
        collectors = list(dict.fromkeys(name.lower().removesuffix(".ripe.net") for name in collectors))
    if any(not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", item) for item in collectors):
        raise ValueError("Use collector names such as route-views2 or rrc00.")
    peer_tokens = tokens(raw.get("peers", ""), "Peer ASNs", 50)
    peers = [str(bounded_int(item.upper().removeprefix("AS"), 1, 4294967295, "Peer ASN"))
             for item in peer_tokens]
    transit = []
    for token in tokens(raw.get("transit", ""), "AS path ASNs", 8, unique=False):
        asn = token.upper().removeprefix("AS")
        if not re.fullmatch(r"[0-9]{1,10}", asn):
            raise ValueError("Enter ASNs in path order, such as 3491 198949 26337.")
        transit.append(str(bounded_int(asn, 1, 4294967295, "AS path ASN")))
    if not (prefixes or peers or transit or (live and collectors)):
        raise ValueError("Enter a prefix, a peer ASN, or a transit ASN.")

    choices = LIVE_PROJECTS if live else PROJECTS
    projects = raw.get("projects", ["ris-live"] if live else ["routeviews", "ris"])
    if (not isinstance(projects, list) or not projects
            or any(not isinstance(project, str) or project not in choices for project in projects)):
        raise ValueError("Choose RIS Live." if live else "Choose Route Views, RIPE RIS, or both.")
    if live and any(not re.fullmatch(r"rrc[0-9]{2}", collector) for collector in collectors):
        raise ValueError("Enter RIS Live collector names such as rrc00 or rrc25.")

    match = raw.get("match", "exact")
    if match not in ("exact", "more", "less", "any"):
        raise ValueError("Choose a prefix match mode.")
    records = "updates" if live else raw.get("records", "updates")
    if records not in ("updates", "ribs", "both"):
        raise ValueError("Choose Updates, RIBs, or both.")

    if mode == "fixed":
        start, end = parse_utc(raw.get("start")), parse_utc(raw.get("end"))
        if start >= end:
            raise ValueError("The end time must be after the start time.")
        time = {"start": utc_text(start), "end": utc_text(end)}
    elif mode == "relative":
        time = {"hours": bounded_int(raw.get("hours"), 1, 8760, "Hours")}
    elif live:
        time = {"minutes": bounded_int(raw.get("minutes", 15), 1, 120, "Stream duration")}
    else:
        raise ValueError("Choose a relative, fixed, or live window.")

    return {
        "prefixes": ", ".join(dict.fromkeys(prefixes)),
        "match": match,
        "collectors": ", ".join(collectors),
        "peers": ", ".join(dict.fromkeys(peers)),
        "transit": " ".join(transit),
        "projects": list(dict.fromkeys(projects)),
        "records": records,
        "mode": mode,
        "max_rows": bounded_int(raw.get("max_rows", 30000), 100, 100000, "Row limit"),
        **time,
    }


def resolve(query):
    if query["mode"] == "fixed":
        return query.copy()
    if query["mode"] == "live":
        start = utc_now()
        end = start + timedelta(minutes=query["minutes"])
        return {**query, "start": utc_text(start), "end": utc_text(end)}
    end = utc_now()
    start = end - timedelta(hours=query["hours"])
    fixed = {key: value for key, value in query.items() if key != "hours"}
    return {**fixed, "mode": "fixed", "start": utc_text(start), "end": utc_text(end)}


def build_command(executable, query):
    start = int(parse_utc(query["start"]).timestamp())
    end = int(parse_utc(query["end"]).timestamp())
    args = [executable, "-d", "broker", "-e", "-w", f"{start},{end}"]
    if query["records"] != "both":
        args.extend(("-t", query["records"]))
    for project in query["projects"]:
        args.extend(("-p", project))
    for collector in query["collectors"].split(", ") if query["collectors"] else ():
        args.extend(("-c", collector))
    for peer in query["peers"].split(", ") if query["peers"] else ():
        args.extend(("-j", peer))
    if query.get("transit"):
        args.extend(("-A", "_" + query["transit"].replace(" ", "_") + "_"))
    if query["prefixes"]:
        match = query["match"]
        terms = [f"prefix {match} {prefix}" for prefix in query["prefixes"].split(", ")]
        args.extend(("-f", " and ".join(terms)))
    return args
