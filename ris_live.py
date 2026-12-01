"""Read RIPE RIS Live updates and write BGPReader-compatible observations."""

from ipaddress import ip_network
import json
import sys

import websocket


ENDPOINT = "wss://ris-live.ripe.net/v1/ws/?client=bgp-workbench"


def subscriptions(query):
    common = {"type": "UPDATE"}
    prefixes = query["prefixes"].split(", ") if query["prefixes"] else []
    if len(prefixes) == 1:
        common.update(prefix=prefixes[0], moreSpecific=query["match"] in ("more", "any"),
                      lessSpecific=query["match"] in ("less", "any"))
    if query["transit"]:
        common["path"] = query["transit"].replace(" ", ",")
        common["require"] = "announcements"
    for collector in query["collectors"].split(", "):
        yield {**common, "host": collector} if collector else common


def rows(query, messages):
    networks = [ip_network(prefix) for prefix in query["prefixes"].split(", ") if prefix]
    peers = set(query["peers"].split(", ")) if query["peers"] else set()
    collectors = set(query["collectors"].split(", ")) if query["collectors"] else set()
    match = query["match"]

    def matches(prefix):
        if not networks:
            return True
        candidate = ip_network(prefix)
        return any(candidate == network
                   or (candidate.version == network.version and (
                       (match in ("more", "any") and candidate.subnet_of(network))
                       or (match in ("less", "any") and candidate.supernet_of(network))))
                   for network in networks)

    for raw in messages:
        event = json.loads(raw)
        if event["type"] == "ris_error":
            raise ValueError(f"RIS Live error: {event.get('data')}")
        if event["type"] != "ris_message":
            continue
        update = event["data"]
        if update["type"] != "UPDATE":
            continue
        collector = update["host"].lower().removesuffix(".ripe.net")
        if (peers and str(update["peer_asn"]) not in peers) or (collectors and collector not in collectors):
            continue
        common = (str(update["timestamp"]), "ris-live", collector, "", "",
                  str(update["peer_asn"]), update["peer"])
        path = [
            "{" + ",".join(map(str, segment)) + "}" if isinstance(segment, list) else str(segment)
            for segment in update.get("path", [])
        ]
        origin = path[-1] if path else ""
        communities = " ".join(":".join(map(str, pair)) for pair in update.get("community", []))
        for announcement in update.get("announcements", []):
            for prefix in announcement["prefixes"]:
                if matches(prefix):
                    yield ("U", "A", *common, prefix, announcement["next_hop"], " ".join(path),
                           origin, communities, "", "")
        for prefix in update.get("withdrawals", []):
            if matches(prefix):
                yield ("U", "W", *common, prefix, "", "", "", "", "", "")


def receive(connection):
    while True:
        message = connection.recv()
        if not message:
            raise ConnectionError("RIS Live closed the connection.")
        yield message


def main(query):
    connection = websocket.create_connection(ENDPOINT, timeout=15, suppress_origin=True)
    try:
        connection.settimeout(None)
        for subscription in subscriptions(query):
            connection.send(json.dumps({"type": "ris_subscribe", "data": subscription}))
        for row in rows(query, receive(connection)):
            print("|".join(row), flush=True)
    finally:
        connection.close(timeout=1)


if __name__ == "__main__":
    try:
        main(json.loads(sys.argv[1]))
    except (OSError, ValueError, websocket.WebSocketException) as error:
        sys.exit(str(error))
