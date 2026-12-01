"""Explain observable community tags using public standards and operator policies."""

from functools import lru_cache
import json
from pathlib import Path
import re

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


# CAIDA snapshot retrieved 2026-12-01. Rank is by customer cone AS count.
# Each network was searched individually. The rows below cover selected documented tags.
# Private community namespaces are interpreted only with explicit operator attribution.
ASRANK_SNAPSHOT = "2026-12-01"
ASRANK_URL = "https://asrank.caida.org/?page_number=1&page_size=40&sort=rank"

NETWORK_DOCUMENTATION = {
    "3356": {
        "rank": 1,
        "name": "Level 3 Parent, LLC",
        "customer_cone_asns": 52579,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/3356"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 31
    },
    "3257": {
        "rank": 2,
        "name": "GTT Communications Inc.",
        "customer_cone_asns": 43663,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/3257",
            "https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 30
    },
    "1299": {
        "rank": 3,
        "name": "Arelion Sweden AB",
        "customer_cone_asns": 42498,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/1299",
            "https://www.arelion.com/our-network/bgp-routing/bgp-communities",
            "https://www.arelion.com/our-network/bgp-routing/bgp-communities/origin"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 37
    },
    "174": {
        "rank": 4,
        "name": "Cogent Communications, LLC",
        "customer_cone_asns": 39658,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/174",
            "https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 20
    },
    "6453": {
        "rank": 5,
        "name": "TATA COMMUNICATIONS (AMERICA) INC",
        "customer_cone_asns": 23566,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/6453"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 25
    },
    "2914": {
        "rank": 6,
        "name": "NTT America, Inc.",
        "customer_cone_asns": 23212,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/2914",
            "https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 41
    },
    "6939": {
        "rank": 7,
        "name": "Hurricane Electric LLC",
        "customer_cone_asns": 22116,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/6939"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 25
    },
    "6461": {
        "rank": 8,
        "name": "Zayo Bandwidth",
        "customer_cone_asns": 21766,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/6461",
            "https://www.zayo.com/bgp-communities/"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 49
    },
    "6762": {
        "rank": 9,
        "name": "Telecom Italia Sparkle S.p.A.",
        "customer_cone_asns": 20023,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/6762",
            "https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 32
    },
    "3491": {
        "rank": 10,
        "name": "PCCW Global (HK) Limited",
        "customer_cone_asns": 17153,
        "searched": "2026-12-01",
        "sources": [
            "https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 46
    },
    "9002": {
        "rank": 11,
        "name": "RETN Limited",
        "customer_cone_asns": 12133,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/9002",
            "https://lg.retn.net/bgp-communities.html"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 32
    },
    "6797": {
        "rank": 12,
        "name": "GlobalConnect AB",
        "customer_cone_asns": 10021,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/6797",
            "https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 19
    },
    "12956": {
        "rank": 13,
        "name": "TELEFONICA GLOBAL SOLUTIONS SL",
        "customer_cone_asns": 7968,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/12956"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 25
    },
    "5511": {
        "rank": 14,
        "name": "Orange S.A.",
        "customer_cone_asns": 7560,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/5511",
            "https://wholesale.orange.com/portail/resources/other/Orange_BGP_Best_Practices_for_IPT_Customers.pdf"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 25
    },
    "1273": {
        "rank": 15,
        "name": "Vodafone Group PLC",
        "customer_cone_asns": 7544,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/1273",
            "https://www.vodafone.com/business/privacy/customer-taggable-community-attribute-values"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 4
    },
    "4637": {
        "rank": 16,
        "name": "Telstra International Limited",
        "customer_cone_asns": 6943,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/4637"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 16
    },
    "12389": {
        "rank": 17,
        "name": "PJSC Rostelecom",
        "customer_cone_asns": 4549,
        "searched": "2026-12-01",
        "sources": [
            "https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 45
    },
    "13786": {
        "rank": 18,
        "name": "Seabras 1 USA, LLC",
        "customer_cone_asns": 4461,
        "searched": "2026-12-01",
        "sources": [
            "https://www.as13786.net/bgp-communities.html"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 3
    },
    "7195": {
        "rank": 19,
        "name": "EDGEUNO S.A.S",
        "customer_cone_asns": 4173,
        "searched": "2026-12-01",
        "sources": [
            "https://edgeuno.com/bgp?lang=en"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 26
    },
    "3320": {
        "rank": 20,
        "name": "Deutsche Telekom AG",
        "customer_cone_asns": 4137,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/3320",
            "https://wholesale.telekom.com/fileadmin/user_upload/documents/global/downloads/BGP_Signaling_for_AS3320.pdf"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 19
    },
    "1031": {
        "rank": 21,
        "name": "PEER 1031 LLC",
        "customer_cone_asns": 4107,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "37468": {
        "rank": 22,
        "name": "Angola Cables",
        "customer_cone_asns": 4083,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/37468"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 21
    },
    "22356": {
        "rank": 23,
        "name": "Durand do Brasil Ltda",
        "customer_cone_asns": 3989,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "9498": {
        "rank": 24,
        "name": "Bharti Airtel Limited",
        "customer_cone_asns": 3950,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/9498"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 2
    },
    "58453": {
        "rank": 25,
        "name": "China Mobile International Limited",
        "customer_cone_asns": 3723,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "52320": {
        "rank": 26,
        "name": "GlobeNet Cabos Submarinos Colombia, S.A.S.",
        "customer_cone_asns": 3648,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "3216": {
        "rank": 27,
        "name": "PJSC \"Vimpelcom\"",
        "customer_cone_asns": 3531,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/3216"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 9
    },
    "701": {
        "rank": 28,
        "name": "Verizon Business",
        "customer_cone_asns": 3325,
        "searched": "2026-12-01",
        "sources": [
            "https://onestep.net/communities/as701/"
        ],
        "source_types": [
            "Archived vendor document"
        ],
        "status": "Selected documented tags",
        "exact_tags": 11
    },
    "31133": {
        "rank": 29,
        "name": "PJSC MegaFon",
        "customer_cone_asns": 3112,
        "searched": "2026-12-01",
        "sources": [
            "https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 6
    },
    "16735": {
        "rank": 30,
        "name": "ALGAR TELECOM S/A",
        "customer_cone_asns": 3109,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "20485": {
        "rank": 31,
        "name": "Joint Stock Company TransTeleCom",
        "customer_cone_asns": 2969,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/20485",
            "https://rest.db.ripe.net/search.json?query-string=AS20485&type-filter=aut-num&source=ripe-nonauth&source=ripe"
        ],
        "source_types": [
            "Operator documentation",
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 21
    },
    "7473": {
        "rank": 32,
        "name": "Singapore Telecommunications (SINGTEL Internet Exchange)",
        "customer_cone_asns": 2851,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "33891": {
        "rank": 33,
        "name": "Core-Backbone GmbH",
        "customer_cone_asns": 2808,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/33891"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 25
    },
    "57304": {
        "rank": 34,
        "name": "JSC \"RetnNet\"",
        "customer_cone_asns": 2709,
        "searched": "2026-12-01",
        "sources": [
            "https://lg.retn.ru/bgp-communities.html"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 9
    },
    "6830": {
        "rank": 35,
        "name": "Liberty Global Europe Holding B.V.",
        "customer_cone_asns": 2703,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/6830"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 6
    },
    "4755": {
        "rank": 36,
        "name": "Tata Communications Limited",
        "customer_cone_asns": 2654,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "7018": {
        "rank": 37,
        "name": "AT&T Enterprises, LLC",
        "customer_cone_asns": 2650,
        "searched": "2026-12-01",
        "sources": [
            "https://bgp.tools/communities/7018"
        ],
        "source_types": [
            "Public catalog"
        ],
        "status": "Selected documented tags",
        "exact_tags": 7
    },
    "23764": {
        "rank": 38,
        "name": "China Telecom Global Limited",
        "customer_cone_asns": 2643,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    },
    "20764": {
        "rank": 39,
        "name": "CJSC RASCOM",
        "customer_cone_asns": 2636,
        "searched": "2026-12-01",
        "sources": [
            "https://noc.rascom.ru/communities_en.html"
        ],
        "source_types": [
            "Operator documentation"
        ],
        "status": "Selected documented tags",
        "exact_tags": 34
    },
    "39686": {
        "rank": 40,
        "name": "Eurofiber Nederland BV",
        "customer_cone_asns": 2401,
        "searched": "2026-12-01",
        "sources": [],
        "source_types": [],
        "status": "No verified meanings found",
        "exact_tags": 0
    }
}

# Tuples contain category, documented meaning, source URL, and source type.
OPERATOR_TAGS = {
    # AS3356 — Level 3 Parent, LLC
    '3356': {
        '3356:70': (
            'Local preference',
            'Request Lumen local preference 70.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:80': (
            'Local preference',
            'Request Lumen local preference 80.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:89': (
            'Local preference',
            'Request Lumen local preference 89.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:90': (
            'Local preference',
            'Request Lumen local preference 90.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:100': (
            'Local preference',
            'Request Lumen local preference 100.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:123': (
            'Informational',
            'Customer route.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:666': (
            'Informational',
            'Peer route.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2001': (
            'Informational',
            'CHI1 - Chicago.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2002': (
            'Informational',
            'SDG1 - San Diego.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2003': (
            'Informational',
            'LAX1 - Los Angeles.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2004': (
            'Informational',
            'DEN1 - Denver.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2005': (
            'Informational',
            'PHI1 - Philadelphia.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2006': (
            'Informational',
            'WDC1 - Washington DC.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2007': (
            'Informational',
            'DET1 - Detroit.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2008': (
            'Informational',
            'DAL1 - Dallas.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2009': (
            'Informational',
            'SFO1 - San Francisco.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2010': (
            'Informational',
            'NYC1 - New York City.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2011': (
            'Informational',
            'SJO1 - San Jose.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2012': (
            'Informational',
            'SEA1 - Seattle.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2013': (
            'Informational',
            'ATL1 - Atlanta.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2014': (
            'Informational',
            'HOU1 - Houston.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2015': (
            'Informational',
            'BOS1 - Boston.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2016': (
            'Informational',
            'MIN1 - Minneapolis.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2017': (
            'Informational',
            'HON1 - Honolulu.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2018': (
            'Informational',
            'WEE1 - Weehawken.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2019': (
            'Informational',
            'BAL1 - Baltimore.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2020': (
            'Informational',
            'CIN1 - Cincinnati.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2021': (
            'Informational',
            'STM1 - Stamford.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2022': (
            'Informational',
            'MIA1 - Miami.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:2023': (
            'Informational',
            'TMP1 - Tampa.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
        '3356:9999': (
            'Policy signal',
            'Request traffic blackholing.',
            'https://bgp.tools/communities/3356',
            'Public catalog',
        ),
    },
    # AS3257 — GTT Communications Inc.
    '3257': {
        '3257:4000': (
            'Informational',
            'tags a GTT customer route.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:5000': (
            'Informational',
            'a GTT originated route.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:6001': (
            'Informational',
            'temporary dbb class 1 (allocation policy to be defined).',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:6002': (
            'Informational',
            'temporary dbb class 2 (allocation policy to be defined).',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:6003': (
            'Informational',
            'temporary dbb class 3 (allocation policy to be defined).',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:6004': (
            'Informational',
            'temporary dbb class 4 (allocation policy to be defined).',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:6005': (
            'Informational',
            'temporary dbb class 5 (allocation policy to be defined).',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50001': (
            'Informational',
            'route originated in Europe.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50002': (
            'Informational',
            'route originated in the US and Canada.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50003': (
            'Informational',
            'route originated in Asia.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50004': (
            'Informational',
            'route originated in South America.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:50005': (
            'Informational',
            'route originated in Africa.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:50100': (
            'Informational',
            'regions by route miles.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50110': (
            'Informational',
            'route originated in central Europe.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50111': (
            'Informational',
            'route originated in outer Europe.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50120': (
            'Informational',
            'route originated in US east coast.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50121': (
            'Informational',
            'route originated in US west coast.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50122': (
            'Informational',
            'route originated in US Canada outer regions.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50130': (
            'Informational',
            'route originated in Asia.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:50140': (
            'Informational',
            'route originated in South America.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:50150': (
            'Informational',
            'route originated in Africa.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:51100': (
            'Informational',
            'route originated in the US east coast.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:51101': (
            'Informational',
            'route originated in NYC.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:51102': (
            'Informational',
            'route originated in WAS.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:51103': (
            'Informational',
            'route originated in MIA.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:51104': (
            'Informational',
            'route originated in ATL.',
            'https://www.gtt.net/services/managed-networking/internet/ip-transit/bgp-communities/',
            'Operator documentation',
        ),
        '3257:51105': (
            'Informational',
            'route originated in BOS.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:51106': (
            'Informational',
            'route originated in PHI.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:51107': (
            'Informational',
            'route originated in CHA.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
        '3257:51108': (
            'Informational',
            'route originated in ORL.',
            'https://bgp.tools/communities/3257',
            'Public catalog',
        ),
    },
    # AS1299 — Arelion Sweden AB
    '1299': {
        '1299:50': (
            'Informational',
            'Lowest possible, backup.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:150': (
            'Informational',
            'Equal to peer, backup.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:661': (
            'Policy signal',
            'Regional RTBH, discard traffic inside region where announced.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:666': (
            'Policy signal',
            'Global RTBH.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:1000': (
            'Informational',
            'AS1299 customer-cone route.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities/origin',
            'Operator documentation',
        ),
        '1299:4000': (
            'Informational',
            'Peer or content-connect customer route.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities/origin',
            'Operator documentation',
        ),
        '1299:10050': (
            'Local preference',
            'Request local preference 50 outside the announcing continent.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:10150': (
            'Local preference',
            'Request local preference 150 outside the announcing continent.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:12050': (
            'Local preference',
            'Request local preference 50 in Europe.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:12150': (
            'Local preference',
            'Request local preference 150 in Europe.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:15050': (
            'Local preference',
            'Request local preference 50 in North America.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:15150': (
            'Local preference',
            'Request local preference 150 in North America.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:17050': (
            'Local preference',
            'Request local preference 50 in Asia Pacific.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:17150': (
            'Local preference',
            'Request local preference 150 in Asia Pacific.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities',
            'Operator documentation',
        ),
        '1299:20000': (
            'Informational',
            'EU Peers.',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20100': (
            'Informational',
            'Copenhagen (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20110': (
            'Informational',
            'Gothenburg (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20200': (
            'Informational',
            'Stockholm (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20210': (
            'Informational',
            'Kaunas vls Vilnius (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20220': (
            'Informational',
            'Oslo (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20230': (
            'Informational',
            'Helsinki (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:20240': (
            'Informational',
            'Tallinn (Peer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:25000': (
            'Informational',
            'North American Peers.',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:27000': (
            'Informational',
            'Asia+Pacific Peers.',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30000': (
            'Informational',
            'EU Customers.',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30100': (
            'Informational',
            'Copenhagen (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30110': (
            'Informational',
            'Gothenburg (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30200': (
            'Informational',
            'Stockholm (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30210': (
            'Informational',
            'Kaunas vls Vilnius (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30220': (
            'Informational',
            'Oslo (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30230': (
            'Informational',
            'Helsinki (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:30240': (
            'Informational',
            'Tallinn (Customer).',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:35000': (
            'Informational',
            'North American Customers.',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:37000': (
            'Informational',
            'Asia+Pacific Customers.',
            'https://bgp.tools/communities/1299',
            'Public catalog',
        ),
        '1299:52000': (
            'Informational',
            'Route learned in Europe.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities/origin',
            'Operator documentation',
        ),
        '1299:55000': (
            'Informational',
            'Route learned in North America.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities/origin',
            'Operator documentation',
        ),
        '1299:57000': (
            'Informational',
            'Route learned in Asia Pacific.',
            'https://www.arelion.com/our-network/bgp-routing/bgp-communities/origin',
            'Operator documentation',
        ),
    },
    # AS174 — Cogent Communications, LLC
    '174': {
        '174:10': (
            'Local preference',
            'Request Cogent local preference 10.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:70': (
            'Local preference',
            'Request Cogent local preference 70.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:120': (
            'Local preference',
            'Request Cogent local preference 120.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:125': (
            'Local preference',
            'Request Cogent local preference 125.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:135': (
            'Local preference',
            'Request Cogent local preference 135.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:140': (
            'Local preference',
            'Request Cogent local preference 140.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:950': (
            'Export restriction',
            'Request no export from AS174 in South America.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:960': (
            'Export restriction',
            'Request no export from AS174 in Asia Pacific.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:962': (
            'Local preference',
            'Set localpref to 10 upon entering AP Region from other regions of the Cogent backbone.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:970': (
            'Export restriction',
            'Request no export from AS174 in North America.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:972': (
            'Local preference',
            'Set localpref to 10 upon entering NA Region from other regions of the Cogent backbone.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:980': (
            'Export restriction',
            'Request no export from AS174 in Europe.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:982': (
            'Local preference',
            'Set localpref to 10 upon entering EU Region from other regions of the Cogent backbone.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:990': (
            'Export restriction',
            'Request no export from AS174 globally.',
            'https://www.cogentco.com/files/docs/customer_service/guide/global_cogent_customer_user_guide.pdf',
            'Operator documentation',
        ),
        '174:21000': (
            'Informational',
            'Route is learned from NA (North America) non-customer.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:21001': (
            'Informational',
            'Route is NA internal or customer route.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:21100': (
            'Informational',
            'Route is learned from EU (Europe) non-customer.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:21101': (
            'Informational',
            'Route is an EU internal or customer route.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:21200': (
            'Informational',
            'Route is learned from AP (Asia Pacific) non-customer.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
        '174:21201': (
            'Informational',
            'Route is an AP internal or customer route.',
            'https://bgp.tools/communities/174',
            'Public catalog',
        ),
    },
    # AS6453 — TATA COMMUNICATIONS (AMERICA) INC
    '6453': {
        '6453:50': (
            'Informational',
            'Customer route.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:86': (
            'Informational',
            'Peer route.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1000': (
            'Informational',
            'North America.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1100': (
            'Informational',
            'North America - East Coast.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1102': (
            'Informational',
            'Newark - 165 Halsey.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1103': (
            'Informational',
            'Ashburn - Equinix.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1106': (
            'Informational',
            'Montreal.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1107': (
            'Informational',
            'Laurentides.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1110': (
            'Informational',
            'Miami - NAP of Americas.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1111': (
            'Informational',
            'New York - Switch and Data.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1112': (
            'Informational',
            'New York - 32 AOA.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1113': (
            'Informational',
            'New York - 60 Hudson.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1114': (
            'Informational',
            'New York - 111 8th Avenue.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1115': (
            'Informational',
            'Manassas - EvoSwitch.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1116': (
            'Informational',
            'New Jersey - Wall.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1117': (
            'Informational',
            'New Jersey - Secaucus.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1200': (
            'Informational',
            'North America - Central North.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1202': (
            'Informational',
            'Chicago - Equinix.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1203': (
            'Informational',
            'Toronto.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1204': (
            'Informational',
            'Toronto - Equinix tnk.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1205': (
            'Informational',
            'Toronto - ORANO.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1206': (
            'Informational',
            'Toronto - Neutral Data.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1207': (
            'Informational',
            'Toronto - Cologix.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1300': (
            'Informational',
            'North America - West Coast.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
        '6453:1301': (
            'Informational',
            'Palo Alto - Equinix.',
            'https://bgp.tools/communities/6453',
            'Public catalog',
        ),
    },
    # AS2914 — NTT America, Inc.
    '2914': {
        '2914:410': (
            'Informational',
            'NTT and customer route.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:411': (
            'AS path prepending',
            'prepends o/b to customer 1x.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:412': (
            'AS path prepending',
            'prepends o/b to customer 2x.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:413': (
            'AS path prepending',
            'prepends o/b to customer 3x.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:420': (
            'Informational',
            'Peer routes.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:421': (
            'AS path prepending',
            'prepends o/b to peers 1x.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:422': (
            'AS path prepending',
            'prepends o/b to peers 2x.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:423': (
            'AS path prepending',
            'prepends o/b to peers 3x.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:429': (
            'Export restriction',
            'do not advertise to any peers.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:435': (
            'Local preference',
            'Request local preference 50 outside the connected country.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:436': (
            'Local preference',
            'Request local preference 50 outside the connected region.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:439': (
            'Export restriction',
            '2914:439 do not advertise to any peers outside region.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:450': (
            'Local preference',
            'Request local preference 96 for customer fallback.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:460': (
            'Local preference',
            'Request local preference 98 for peer backup.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:470': (
            'Local preference',
            'Request local preference 100, equal to a peer.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:480': (
            'Local preference',
            'Request local preference 110 for customer backup.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:490': (
            'Local preference',
            'Request customer-default local preference 120.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:666': (
            'Policy signal',
            'Request traffic blackholing.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:1001': (
            'Informational',
            'Route learned in Reston, Virginia.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:1002': (
            'Informational',
            'Atlanta, GA.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1003': (
            'Informational',
            'Chicago, IL.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1004': (
            'Informational',
            'Metro tag shared by Dallas and Houston.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:1005': (
            'Informational',
            'Los Angeles, CA.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1006': (
            'Informational',
            'Miami, FL.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1007': (
            'Informational',
            'Seattle, WA.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1008': (
            'Informational',
            'Metro tag shared by Palo Alto, San Jose and San Francisco.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:1009': (
            'Informational',
            'Metro tag shared by New York and Newark.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:1010': (
            'Informational',
            'Sacramento, CA.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1011': (
            'Informational',
            'Boston, MA.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1012': (
            'Informational',
            'Toronto, Canada.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1013': (
            'Informational',
            'Denver, CO.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1014': (
            'Informational',
            'Phoenix, AZ.',
            'https://bgp.tools/communities/2914',
            'Public catalog',
        ),
        '2914:1201': (
            'Informational',
            'Metro tag shared by Dusseldorf and Frankfurt.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4011': (
            'AS path prepending',
            'prepend o/b to all customers 1x in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4012': (
            'AS path prepending',
            'prepend o/b to all customers 2x in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4013': (
            'AS path prepending',
            'prepend o/b to all customers 3x in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4021': (
            'AS path prepending',
            'prepend o/b to all peers 1x in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4022': (
            'AS path prepending',
            'prepend o/b to all peers 2x in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4023': (
            'AS path prepending',
            'prepend o/b to all peers 3x in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4029': (
            'Export restriction',
            'do not advertise to any peer in North America.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
        '2914:4211': (
            'AS path prepending',
            'prepend o/b to all customers 1x in Europe.',
            'https://www.gin.ntt.net/support-center/policies-procedures/routing/?noamp=mobile',
            'Operator documentation',
        ),
    },
    # AS6939 — Hurricane Electric LLC
    '6939': {
        '6939:1000': (
            'Informational',
            'Customer Route.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8008': (
            'Informational',
            'Learned in Albania.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8031': (
            'Informational',
            'Learned in Azerbaijan.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8032': (
            'Informational',
            'Learned in Argentina.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8036': (
            'Informational',
            'Learned in Australia.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8040': (
            'Informational',
            'Learned in Austria.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8048': (
            'Informational',
            'Learned in Bahrain.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8050': (
            'Informational',
            'Learned in Bangladesh.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8051': (
            'Informational',
            'Learned in Armenia.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8052': (
            'Informational',
            'Learned in Barbados.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8056': (
            'Informational',
            'Learned in Belgium.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8060': (
            'Informational',
            'Learned in Bermuda.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8068': (
            'Informational',
            'Learned in Bolivia.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8070': (
            'Informational',
            'Learned in Bosnia and Herzegovina.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8072': (
            'Informational',
            'Learned in Botswana.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8112': (
            'Informational',
            'Learned in Belarus.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8533': (
            'Informational',
            'Learned in Aruba.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:8660': (
            'Informational',
            'Learned in Anguilla.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9001': (
            'Informational',
            'Learned in North America.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9002': (
            'Informational',
            'Learned in EU.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9003': (
            'Informational',
            'Learned in APAC.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9004': (
            'Informational',
            'Learned in Africa.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9005': (
            'Informational',
            'Learned in South America.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9006': (
            'Informational',
            'Learned in Oceania.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
        '6939:9007': (
            'Informational',
            'Learned in Middle East.',
            'https://bgp.tools/communities/6939',
            'Public catalog',
        ),
    },
    # AS6461 — Zayo Bandwidth
    '6461': {
        '6461:2000': (
            'Informational',
            'Customer in Asia.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2001': (
            'Informational',
            'Customer in Western US.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2002': (
            'Informational',
            'Customer in Central US.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2003': (
            'Informational',
            'Customer in Eastern US.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2004': (
            'Informational',
            'Customer in Western EU.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2005': (
            'Informational',
            'Customer in Eastern EU.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2006': (
            'Informational',
            'Customer in Western Canada.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2007': (
            'Informational',
            'Customer in Eastern Canada.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2008': (
            'Informational',
            'Customer in Australia.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2009': (
            'Informational',
            'Customer in Africa.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2010': (
            'Informational',
            'Customer in Central Canada.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2100': (
            'Informational',
            'Customer in Japan.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2101': (
            'Informational',
            'Customer in the United States.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2102': (
            'Informational',
            'Customer in the Netherlands.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2103': (
            'Informational',
            'Customer in France.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2104': (
            'Informational',
            'Customer in Denark.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2105': (
            'Informational',
            'Customer in Ireland.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2106': (
            'Informational',
            'Customer in Germany.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:2107': (
            'Informational',
            'Customer in the United Kingdom.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:5000': (
            'Export restriction',
            'suppress announcement to all peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5001': (
            'AS path prepending',
            'prepend once to all peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5002': (
            'AS path prepending',
            'prepend twice to all peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5003': (
            'AS path prepending',
            'prepend three times to all peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5004': (
            'Export restriction',
            'suppress to all IXP peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5005': (
            'Export restriction',
            'suppress to all remote IXP peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5010': (
            'Export restriction',
            'suppress announcement to EU peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5011': (
            'AS path prepending',
            'prepend once to EU peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5012': (
            'AS path prepending',
            'prepend twice to EU peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5013': (
            'AS path prepending',
            'prepend three times to EU peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5014': (
            'Export restriction',
            'suppress announcement to APAC peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5015': (
            'AS path prepending',
            'prepend once to APAC peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5016': (
            'AS path prepending',
            'prepend twice to APAC peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5017': (
            'AS path prepending',
            'prepend three times to APAC peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5018': (
            'Export restriction',
            'suppress announcement to LATAM peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5019': (
            'AS path prepending',
            'prepend once to LATAM peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5020': (
            'AS path prepending',
            'prepend twice to LATAM peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5021': (
            'AS path prepending',
            'prepend three times to LATAM peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5022': (
            'Export restriction',
            'suppress announcement to NA peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5023': (
            'AS path prepending',
            'prepend once to NA peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5024': (
            'AS path prepending',
            'prepend twice to NA peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5025': (
            'AS path prepending',
            'prepend three times to NA peers.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5060': (
            'Local preference',
            'set local pref to 60.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5100': (
            'Local preference',
            'set local pref to 100.',
            'https://www.zayo.com/bgp-communities/',
            'Operator documentation',
        ),
        '6461:5994': (
            'Informational',
            'Peering session in APAC.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:5995': (
            'Informational',
            'Public peering exchange.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:5996': (
            'Informational',
            'Peering in the EU.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:5997': (
            'Informational',
            'Peer.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:5998': (
            'Informational',
            'Customer.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
        '6461:5999': (
            'Informational',
            'Internal resource.',
            'https://bgp.tools/communities/6461',
            'Public catalog',
        ),
    },
    # AS6762 — Telecom Italia Sparkle S.p.A.
    '6762': {
        '6762:30': (
            'Informational',
            'Route learnt in Europe.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:31': (
            'Informational',
            'Route learnt in North-America.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:32': (
            'Informational',
            'Route learnt in South-America.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:33': (
            'Informational',
            'Route learnt in Asia.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:34': (
            'Informational',
            'Route learnt in Africa.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:40': (
            'Informational',
            'Route learnt from a customer.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:1050': (
            'Local preference',
            'Set local preference to 50 (backup route).',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:1070': (
            'Local preference',
            'Set local preference to 70 (lower than peering).',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:1090': (
            'Local preference',
            'Set local preference to 90 (same as peering).',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:10120': (
            'Informational',
            'Route learnt in Dallas.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:10130': (
            'Informational',
            'Route learnt in Ashburn.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:10160': (
            'Informational',
            'Route learnt in El Paso.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:12500': (
            'Informational',
            'Route learnt in Djibouti.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:13000': (
            'Informational',
            'Route learnt in Athens.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:13100': (
            'Informational',
            'Route learnt in Amsterdam.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:13930': (
            'Informational',
            'Route learnt in Catania.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:14000': (
            'Informational',
            'Route learnt in Bucarest.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:14900': (
            'Informational',
            'Route learnt in Frankfurt.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:15400': (
            'Informational',
            'Route learnt in Buenos Aires.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:15580': (
            'Informational',
            'Route learnt in Fortaleza.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:15701': (
            'Informational',
            'Route learnt in Bogota.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:15759': (
            'Informational',
            'Route learnt in Cartagena.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:18500': (
            'Informational',
            'Route learnt in Hong Kong.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:19000': (
            'Informational',
            'Route learnt in Istanbul.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:19623': (
            'Informational',
            'Route learnt in Aqaba.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:19640': (
            'Informational',
            'Route learnt in Erbil.',
            'https://www.tisparkle.com/BGP-Community-support-for-AS6762-Customers',
            'Operator documentation',
        ),
        '6762:20094': (
            'Export restriction',
            'Do not announce to EQUINIX Singapore.',
            'https://bgp.tools/communities/6762',
            'Public catalog',
        ),
        '6762:20095': (
            'Export restriction',
            'Do not announce to STHIX Stockholm.',
            'https://bgp.tools/communities/6762',
            'Public catalog',
        ),
        '6762:20096': (
            'Export restriction',
            'Do not announce to PAIX Palo Alto.',
            'https://bgp.tools/communities/6762',
            'Public catalog',
        ),
        '6762:20097': (
            'Export restriction',
            'Do not announce to DECIX.',
            'https://bgp.tools/communities/6762',
            'Public catalog',
        ),
        '6762:20098': (
            'Export restriction',
            'Do not announce to AMSIX.',
            'https://bgp.tools/communities/6762',
            'Public catalog',
        ),
        '6762:20099': (
            'Export restriction',
            'Do not announce to LINX.',
            'https://bgp.tools/communities/6762',
            'Public catalog',
        ),
    },
    # AS3491 — PCCW Global (HK) Limited
    '3491': {
        '3491:100': (
            'Informational',
            'Customer route learned at North America (East Coast).',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:200': (
            'Informational',
            'Customer route learned at North America (West Coast).',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:300': (
            'Informational',
            'Customer route learned at Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:400': (
            'Informational',
            'Customer route learned at Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:401': (
            'Informational',
            'Customer route learned at HKG04 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:404': (
            'Informational',
            'Customer route learned at HKG08 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:406': (
            'Informational',
            'Customer route learned at HKG15 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:407': (
            'Informational',
            'Customer route learned at HKG05 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:415': (
            'Informational',
            'Customer route learned at HKG12 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:420': (
            'Informational',
            'Customer route learned at HKG31 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:429': (
            'Informational',
            'Customer route learned at HKG39 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:436': (
            'Informational',
            'Customer route learned at HKG33 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:440': (
            'Informational',
            'Customer route learned at HKG14 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:441': (
            'Informational',
            'Customer route learned at HKG02 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:500': (
            'Informational',
            'Customer route learned at Africa.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:700': (
            'Informational',
            'Customer route learned at Australia.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:999': (
            'Policy signal',
            'Request global traffic blackholing.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:1000': (
            'Informational',
            'Peer route learned at North America (East Coast).',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:2000': (
            'Informational',
            'Peer route learned at North America (West Coast).',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:3000': (
            'Informational',
            'Peer route learned at Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4000': (
            'Informational',
            'Peer route learned at Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4001': (
            'Informational',
            'Peer route learned at HKG04 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4004': (
            'Informational',
            'Peer route learned at HKG08 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4006': (
            'Informational',
            'Peer route learned at HKG15 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4007': (
            'Informational',
            'Peer route learned at HKG05 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4015': (
            'Informational',
            'Peer route learned at HKG12 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4020': (
            'Informational',
            'Peer route learned at HKG31 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4029': (
            'Informational',
            'Peer route learned at HKG39 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4036': (
            'Informational',
            'Peer route learned at HKG33 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4040': (
            'Informational',
            'Peer route learned at HKG14 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:4041': (
            'Informational',
            'Peer route learned at HKG02 Hong Kong.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:5000': (
            'Informational',
            'Peer route learned at Africa.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:7000': (
            'Informational',
            'Peer route learned at Australia.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:9001': (
            'Informational',
            'Customer route.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:9002': (
            'Informational',
            'Peer route.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:9003': (
            'Informational',
            'PCCW originated route.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:51001': (
            'Local preference',
            'Request local preference 190 globally.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:51002': (
            'Local preference',
            'Request local preference 180 globally.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:51010': (
            'Local preference',
            'Request local preference 150 globally.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:51011': (
            'Local preference',
            'Request local preference 70 globally.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:51012': (
            'Local preference',
            'Request local preference 60 globally.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:60040': (
            'Export restriction',
            'Request no export to AS174.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:60110': (
            'Export restriction',
            'Request no export to AS2914.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:60150': (
            'Export restriction',
            'Request no export to AS3356.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:61110': (
            'Export restriction',
            'Request no export to AS1299.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '3491:62230': (
            'Export restriction',
            'Request no export to AS58453.',
            'https://rest.db.ripe.net/search.json?query-string=AS3491&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
    },
    # AS9002 — RETN Limited
    '9002': {
        '9002:0': (
            'Informational',
            'Downstream route.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:666': (
            'Policy signal',
            'Request traffic blackholing.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:9002': (
            'Informational',
            'Peer route.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:64605': (
            'Informational',
            'AT (Austria).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64607': (
            'Informational',
            'BE (Belgium).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64608': (
            'Informational',
            'BG (Bulgaria).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64609': (
            'Informational',
            'BY (Belarus).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64611': (
            'Informational',
            'CH (Switzerland).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64613': (
            'Informational',
            'CZ (Czech Republic).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64615': (
            'Informational',
            'DE (Germany).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64617': (
            'Informational',
            'DK (Denmark).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64619': (
            'Informational',
            'EE (Estonia).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64621': (
            'Informational',
            'ES (Spain).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64623': (
            'Informational',
            'FI (Finland).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64627': (
            'Informational',
            'FR (France).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64631': (
            'Informational',
            'HR (Croatia).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64633': (
            'Informational',
            'HU (Hungary).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64635': (
            'Informational',
            'IE (Ireland).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64641': (
            'Informational',
            'IT (Italy).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64645': (
            'Informational',
            'LT (Lithuania).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64649': (
            'Informational',
            'LV (Latvia).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64653': (
            'Informational',
            'MD (Moldova).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64657': (
            'Informational',
            'NL (Netherlands).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64661': (
            'Informational',
            'PL (Poland).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64663': (
            'Informational',
            'RO (Romania).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:64665': (
            'Informational',
            'RS (Serbia).',
            'https://bgp.tools/communities/9002',
            'Public catalog',
        ),
        '9002:65530': (
            'AS path prepending',
            'Request 0 AS prepends to all peers.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:65531': (
            'AS path prepending',
            'Request 1 AS prepends to all peers.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:65532': (
            'AS path prepending',
            'Request 2 AS prepends to all peers.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:65533': (
            'AS path prepending',
            'Request 3 AS prepends to all peers.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:65534': (
            'AS path prepending',
            'Request 4 AS prepends to all peers.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
        '9002:65535': (
            'Informational',
            'Request customer-only export.',
            'https://lg.retn.net/bgp-communities.html',
            'Operator documentation',
        ),
    },
    # AS6797 — GlobalConnect AB
    '6797': {
        '6797:666': (
            'Policy signal',
            'Request RTBH after customer activation.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:60501': (
            'Export restriction',
            'Request no export to transit. Customer activation required.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:60502': (
            'Export restriction',
            'Request no export to transit and peers. Customer activation required.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:60591': (
            'Local preference',
            'Request lowest local preference. Customer activation required.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:60594': (
            'Local preference',
            'Request low local preference. Customer activation required.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:60596': (
            'Local preference',
            'Request high local preference. Customer activation required.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64208': (
            'Informational',
            'Route learned in Denmark.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64246': (
            'Informational',
            'Route learned in Finland.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64248': (
            'Informational',
            'Route learned in Aaland.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64276': (
            'Informational',
            'Route learned in Germany.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64528': (
            'Informational',
            'Route learned in Netherlands.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64578': (
            'Informational',
            'Route learned in Norway.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64752': (
            'Informational',
            'Route learned in Sweden.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:64826': (
            'Informational',
            'Route learned in United Kingdom.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:65001': (
            'Informational',
            'Announce to transit.',
            'https://bgp.tools/communities/6797',
            'Public catalog',
        ),
        '6797:65002': (
            'Informational',
            'Announce to peers.',
            'https://bgp.tools/communities/6797',
            'Public catalog',
        ),
        '6797:65010': (
            'Informational',
            'Route learned from transit.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:65020': (
            'Informational',
            'Route learned from peering.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '6797:65030': (
            'Informational',
            'Route learned from customer.',
            'https://rest.db.ripe.net/search.json?query-string=AS6797&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
    },
    # AS12956 — TELEFONICA GLOBAL SOLUTIONS SL
    '12956': {
        '12956:123': (
            'Informational',
            'Learned from customer.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:321': (
            'Informational',
            'Learned from peer.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:322': (
            'Informational',
            'Learned from paid peer.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4001': (
            'Informational',
            'Learned in Europe.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4002': (
            'Informational',
            'Learned in South/Central America.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4003': (
            'Informational',
            'Learned in North America.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4004': (
            'Informational',
            'Learned in Asia.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4005': (
            'Informational',
            'Learned in Africa.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4010': (
            'Informational',
            'Learned in Spain.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4011': (
            'Informational',
            'Learned in France.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4012': (
            'Informational',
            'Learned in United Kingdom.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4013': (
            'Informational',
            'Learned in Netherlands.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4014': (
            'Informational',
            'Learned in Germany.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4015': (
            'Informational',
            'Learned in Italy.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4016': (
            'Informational',
            'Learned in Belgium.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4020': (
            'Informational',
            'Learned in Brazil.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4021': (
            'Informational',
            'Learned in Peru.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4022': (
            'Informational',
            'Learned in Argentina.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4023': (
            'Informational',
            'Learned in Chile.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4024': (
            'Informational',
            'Learned in Ecuador.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4025': (
            'Informational',
            'Learned in Colombia.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4026': (
            'Informational',
            'Learned in Venezuela.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4027': (
            'Informational',
            'Learned in Uruguay.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4031': (
            'Informational',
            'Learned in Mexico.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
        '12956:4032': (
            'Informational',
            'Learned in Guatemala.',
            'https://bgp.tools/communities/12956',
            'Public catalog',
        ),
    },
    # AS5511 — Orange S.A.
    '5511': {
        '5511:0': (
            'Policy signal',
            'Set NEXT_HOP=Null0. Traffic to host prefix is dropped.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:70': (
            'Local preference',
            'Request Orange local preference 70.',
            'https://wholesale.orange.com/portail/resources/other/Orange_BGP_Best_Practices_for_IPT_Customers.pdf',
            'Operator documentation',
        ),
        '5511:80': (
            'Local preference',
            'Request Orange local preference 80.',
            'https://wholesale.orange.com/portail/resources/other/Orange_BGP_Best_Practices_for_IPT_Customers.pdf',
            'Operator documentation',
        ),
        '5511:90': (
            'Local preference',
            'Request Orange local preference 90.',
            'https://wholesale.orange.com/portail/resources/other/Orange_BGP_Best_Practices_for_IPT_Customers.pdf',
            'Operator documentation',
        ),
        '5511:500': (
            'Informational',
            'European customers.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:501': (
            'Informational',
            'Paris Bagnolet.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:502': (
            'Informational',
            'Paris Pastourelle.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:503': (
            'Informational',
            'Reims.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:504': (
            'Informational',
            'Paris Equinix PA3, Telehouse 2 and Interxion PAR7.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:505': (
            'Informational',
            'Paris Aubervilliers.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:506': (
            'Informational',
            'Bercenay.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:507': (
            'Informational',
            'Marseille.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:508': (
            'Informational',
            'Val de Reuil.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:509': (
            'Informational',
            'Lyon.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:510': (
            'Informational',
            'Paris Clichy.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:511': (
            'Informational',
            'Brussels.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:512': (
            'Informational',
            'Sofia.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:513': (
            'Informational',
            'Prague.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:514': (
            'Informational',
            'Amsterdam.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:515': (
            'Informational',
            'United Kingdom.',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:518': (
            'Informational',
            'Spain (all cities).',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:520': (
            'Informational',
            'Switzerland (Geneva, Zurich).',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:521': (
            'Informational',
            'Germany (Frankfurt).',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:523': (
            'Informational',
            'Austria (Vienna).',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
        '5511:527': (
            'Informational',
            'Portugal (Lisbon).',
            'https://bgp.tools/communities/5511',
            'Public catalog',
        ),
    },
    # AS1273 — Vodafone Group PLC
    '1273': {
        '1273:70': (
            'Local preference',
            'Sets local preference value within AS1273 to 70.',
            'https://bgp.tools/communities/1273',
            'Public catalog',
        ),
        '1273:80': (
            'Local preference',
            'Sets local preference value within AS1273 to 80.',
            'https://bgp.tools/communities/1273',
            'Public catalog',
        ),
        '1273:90': (
            'Local preference',
            'Sets local preference value within AS1273 to 90.',
            'https://bgp.tools/communities/1273',
            'Public catalog',
        ),
        '1273:666': (
            'Policy signal',
            'Request Vodafone traffic blackholing.',
            'https://www.vodafone.com/business/privacy/customer-taggable-community-attribute-values',
            'Operator documentation',
        ),
    },
    # AS4637 — Telstra International Limited
    '4637': {
        '4637:30501': (
            'Informational',
            'Asia-Pacific (including Mainland China) customer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:30502': (
            'Informational',
            'Europe customer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:30504': (
            'Informational',
            'USA customer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:30507': (
            'Informational',
            'Mainland China customer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:31501': (
            'Informational',
            'Asia-Pacific (including Mainland China) internal route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:31502': (
            'Informational',
            'Europe internal route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:31504': (
            'Informational',
            'USA internal route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:31507': (
            'Informational',
            'Mainland China internal route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:32501': (
            'Informational',
            'Asia-Pacific (including Mainland China) peer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:32502': (
            'Informational',
            'Europe peer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:32504': (
            'Informational',
            'USA peer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:32507': (
            'Informational',
            'Mainland China peer route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:33501': (
            'Informational',
            'Asia-Pacific (including Mainland China) transit route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:33502': (
            'Informational',
            'Europe transit route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:33504': (
            'Informational',
            'USA transit route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
        '4637:33507': (
            'Informational',
            'Mainland China transit route.',
            'https://bgp.tools/communities/4637',
            'Public catalog',
        ),
    },
    # AS12389 — PJSC Rostelecom
    '12389': {
        '12389:6010': (
            'Export restriction',
            'Request no export to GTT AS3257.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6011': (
            'AS path prepending',
            'Request 1 AS12389 prepends to GTT AS3257.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6012': (
            'AS path prepending',
            'Request 2 AS12389 prepends to GTT AS3257.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6013': (
            'AS path prepending',
            'Request 3 AS12389 prepends to GTT AS3257.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6019': (
            'AS path prepending',
            'Request advertisement without prepends to GTT AS3257.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6080': (
            'Export restriction',
            'Request no export to PCCW AS3491 in Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6081': (
            'AS path prepending',
            'Request 1 AS12389 prepends to PCCW AS3491 in Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6082': (
            'AS path prepending',
            'Request 2 AS12389 prepends to PCCW AS3491 in Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6083': (
            'AS path prepending',
            'Request 3 AS12389 prepends to PCCW AS3491 in Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6089': (
            'AS path prepending',
            'Request advertisement without prepends to PCCW AS3491 in Asia.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6090': (
            'Export restriction',
            'Request no export to PCCW AS3491 in Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6091': (
            'AS path prepending',
            'Request 1 AS12389 prepends to PCCW AS3491 in Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6092': (
            'AS path prepending',
            'Request 2 AS12389 prepends to PCCW AS3491 in Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6093': (
            'AS path prepending',
            'Request 3 AS12389 prepends to PCCW AS3491 in Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6099': (
            'AS path prepending',
            'Request advertisement without prepends to PCCW AS3491 in Europe.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6120': (
            'Export restriction',
            'Request no export to Arelion AS1299.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6121': (
            'AS path prepending',
            'Request 1 AS12389 prepends to Arelion AS1299.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6122': (
            'AS path prepending',
            'Request 2 AS12389 prepends to Arelion AS1299.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6123': (
            'AS path prepending',
            'Request 3 AS12389 prepends to Arelion AS1299.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6129': (
            'AS path prepending',
            'Request advertisement without prepends to Arelion AS1299.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6140': (
            'Export restriction',
            'Request no export to Vodafone AS1273.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6141': (
            'AS path prepending',
            'Request 1 AS12389 prepends to Vodafone AS1273.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6142': (
            'AS path prepending',
            'Request 2 AS12389 prepends to Vodafone AS1273.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6143': (
            'AS path prepending',
            'Request 3 AS12389 prepends to Vodafone AS1273.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6149': (
            'AS path prepending',
            'Request advertisement without prepends to Vodafone AS1273.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6170': (
            'Export restriction',
            'Request no export to Sparkle AS6762.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6171': (
            'AS path prepending',
            'Request 1 AS12389 prepends to Sparkle AS6762.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6172': (
            'AS path prepending',
            'Request 2 AS12389 prepends to Sparkle AS6762.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6173': (
            'AS path prepending',
            'Request 3 AS12389 prepends to Sparkle AS6762.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6179': (
            'AS path prepending',
            'Request advertisement without prepends to Sparkle AS6762.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6180': (
            'Export restriction',
            'Request no export to Orange AS5511.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6181': (
            'AS path prepending',
            'Request 1 AS12389 prepends to Orange AS5511.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6182': (
            'AS path prepending',
            'Request 2 AS12389 prepends to Orange AS5511.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6183': (
            'AS path prepending',
            'Request 3 AS12389 prepends to Orange AS5511.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6189': (
            'AS path prepending',
            'Request advertisement without prepends to Orange AS5511.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6190': (
            'Export restriction',
            'Request no export to Cogent AS174.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6191': (
            'AS path prepending',
            'Request 1 AS12389 prepends to Cogent AS174.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6192': (
            'AS path prepending',
            'Request 2 AS12389 prepends to Cogent AS174.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6193': (
            'AS path prepending',
            'Request 3 AS12389 prepends to Cogent AS174.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6199': (
            'AS path prepending',
            'Request advertisement without prepends to Cogent AS174.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6990': (
            'Export restriction',
            'Request no export to all upstreams.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6991': (
            'AS path prepending',
            'Request 1 AS12389 prepends to all upstreams.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6992': (
            'AS path prepending',
            'Request 2 AS12389 prepends to all upstreams.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6993': (
            'AS path prepending',
            'Request 3 AS12389 prepends to all upstreams.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '12389:6999': (
            'AS path prepending',
            'Request advertisement without prepends to all upstreams.',
            'https://rest.db.ripe.net/search.json?query-string=AS12389&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
    },
    # AS13786 — Seabras 1 USA, LLC
    '13786': {
        '13786:90': (
            'Local preference',
            'Request local preference 90, below transit preference 100.',
            'https://www.as13786.net/bgp-communities.html',
            'Operator documentation',
        ),
        '13786:290': (
            'Local preference',
            'Request local preference 290, below customer default 300.',
            'https://www.as13786.net/bgp-communities.html',
            'Operator documentation',
        ),
        '13786:666': (
            'Policy signal',
            'Request blackholing for a /32 IPv4 or /128 IPv6 host route.',
            'https://www.as13786.net/bgp-communities.html',
            'Operator documentation',
        ),
    },
    # AS7195 — EDGEUNO S.A.S
    '7195': {
        '7195:1:0': (
            'Informational',
            'Country: USA.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:44:0': (
            'Informational',
            'Country: England.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:49:0': (
            'Informational',
            'Country: Germany.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:51:0': (
            'Informational',
            'Country: Peru.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:52:0': (
            'Informational',
            'Country: Mexico.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:54:0': (
            'Informational',
            'Country: Argentina.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:55:0': (
            'Informational',
            'Country: Brazil.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:56:0': (
            'Informational',
            'Country: Chile.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:57:0': (
            'Informational',
            'Country: Colombia.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:502:0': (
            'Informational',
            'Country: Guatemala.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:593:0': (
            'Informational',
            'Country: Ecuador.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:1939:0': (
            'Informational',
            'Country: Puerto Rico.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:21507:21507': (
            'Informational',
            'City: Bogota.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:21902:21902': (
            'Informational',
            'City: Brasilia.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:32302:32302': (
            'Informational',
            'City: Curitiba.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:52605:52605': (
            'Informational',
            'City: Buenos Aires.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:61518:61518': (
            'Informational',
            'City: Fortaleza.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:61801:61801': (
            'Informational',
            'City: Frankfurt.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:70412:70412': (
            'Informational',
            'City: Guadalajara.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:72101:72101': (
            'Informational',
            'City: Guatemala.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:120124:120124': (
            'Informational',
            'City: Los Angeles.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:120913:120913': (
            'Informational',
            'City: Lima.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:121514:121514': (
            'Informational',
            'City: London.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:130901:130901': (
            'Informational',
            'City: Miami.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:5000000:0': (
            'Informational',
            'Edgeuno Customer.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
        '7195:6000000:0': (
            'Informational',
            'Edgeuno own prefixes.',
            'https://edgeuno.com/bgp?lang=en',
            'Operator documentation',
        ),
    },
    # AS3320 — Deutsche Telekom AG
    '3320': {
        '3320:1101:0': (
            'Informational',
            'route received by customer.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1102:0': (
            'Informational',
            'route received by peer.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1111:0': (
            'Informational',
            'route received in Europe.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1112:0': (
            'Informational',
            'route received in North America.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1113:0': (
            'Informational',
            'route received in PacRim.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1276': (
            'Informational',
            'route received in Germany.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1724': (
            'Informational',
            'route received in Spain.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:1840': (
            'Informational',
            'route received in USA.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:2010': (
            'Informational',
            'route received in Europe.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:2020': (
            'Informational',
            'route received in North America.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:2030': (
            'Informational',
            'route received in PacRim.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:2501:0': (
            'Export restriction',
            'Request no export to peers.',
            'https://wholesale.telekom.com/fileadmin/user_upload/documents/global/downloads/BGP_Signaling_for_AS3320.pdf',
            'Operator documentation',
        ),
        '3320:2503:0': (
            'Export restriction',
            'dtag:req.no-export.to.peer+upstream.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:2511:0': (
            'Informational',
            'Request export to any peer.',
            'https://wholesale.telekom.com/fileadmin/user_upload/documents/global/downloads/BGP_Signaling_for_AS3320.pdf',
            'Operator documentation',
        ),
        '3320:9010': (
            'Informational',
            'route received by customer.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:9020': (
            'Informational',
            'route received by peer.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:9030': (
            'Informational',
            'route received by upstream.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:112276:0': (
            'Informational',
            'route received in Germany.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
        '3320:112826:0': (
            'Informational',
            'route received in Great Britain.',
            'https://bgp.tools/communities/3320',
            'Public catalog',
        ),
    },
    # AS37468 — Angola Cables
    '37468': {
        '37468:666': (
            'Policy signal',
            'Black hole the host (/32 or /128) route to all peers.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1000': (
            'Informational',
            'Learned from upstream providers.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1001': (
            'Informational',
            'Learned from upstream COGENT.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1002': (
            'Informational',
            'Learned from upstream TELIA.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1003': (
            'Informational',
            'Learned from upstream LEVEL3.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1004': (
            'Informational',
            'Learned from upstream TATA.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1005': (
            'Informational',
            'Learned from upstream GTT.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1008': (
            'Informational',
            'Learned from upstream CHINATELECOM.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:1015': (
            'Informational',
            'Learned from upstream TELXIUS.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:2000': (
            'Informational',
            'Learned from public peering points/IXPs.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:3000': (
            'Informational',
            'Learned from customer.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:6661': (
            'Policy signal',
            'Black hole the host (/32 or /128) route to all peers in Africa.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:6662': (
            'Policy signal',
            'Black hole the host (/32 or /128) route to all peers in Europe.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:6663': (
            'Policy signal',
            'Black hole the host (/32 or /128) route to all peers in South America.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:9000': (
            'Informational',
            'Originated at AS37468.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:9100': (
            'Informational',
            'Originated from AFRICA.',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:50090': (
            'Local preference',
            'Set route local-pref to 90 (lowest value possible).',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:50100': (
            'Local preference',
            'Set route local-pref to 100 (equal to upstream routes).',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:50190': (
            'Local preference',
            'Set route local-pref to 190 (peer backup).',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:50200': (
            'Local preference',
            'Set route local-pref to 200 (peer).',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
        '37468:50210': (
            'Local preference',
            'Set route local-pref to 210 (customer backup route).',
            'https://bgp.tools/communities/37468',
            'Public catalog',
        ),
    },
    # AS9498 — Bharti Airtel Limited
    '9498': {
        '9498:55': (
            'Export restriction',
            "don't export to international peers.",
            'https://bgp.tools/communities/9498',
            'Public catalog',
        ),
        '9498:93': (
            'Informational',
            'All international routes.',
            'https://bgp.tools/communities/9498',
            'Public catalog',
        ),
    },
    # AS3216 — PJSC "Vimpelcom"
    '3216': {
        '3216:5010': (
            'Export restriction',
            'Do not announce to Vodafone (Cable&Wireless) uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5020': (
            'Export restriction',
            'Do not announce to Telecom Italia Sparkle uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5030': (
            'Export restriction',
            'Do not announce to PCCW Global uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5040': (
            'Export restriction',
            'Do not announce to Telia Global uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5900': (
            'Export restriction',
            'Do not advertise to any INTERNATIONAL peer or uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5901': (
            'AS path prepending',
            '1 Prepend to INTERNATIONAL peer or uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5902': (
            'AS path prepending',
            '2 Prepend to INTERNATIONAL peer or uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5904': (
            'AS path prepending',
            '4 Prepend to INTERNATIONAL peer or uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
        '3216:5906': (
            'AS path prepending',
            '6 Prepend to INTERNATIONAL peer or uplink.',
            'https://bgp.tools/communities/3216',
            'Public catalog',
        ),
    },
    # AS701 — Verizon Business
    '701': {
        '701:1': (
            'AS path prepending',
            'Request 1 additional AS701 prepends.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:2': (
            'AS path prepending',
            'Request 2 additional AS701 prepends.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:3': (
            'AS path prepending',
            'Request 3 additional AS701 prepends.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:20': (
            'Informational',
            'Request export within Verizon ASes only.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:30': (
            'Informational',
            'Request export within the regional Verizon AS only.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:80': (
            'Local preference',
            'Request Verizon local preference 80.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:90': (
            'Local preference',
            'Request Verizon local preference 90.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:100': (
            'Local preference',
            'Request Verizon local preference 100.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:110': (
            'Local preference',
            'Request Verizon local preference 110.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:120': (
            'Local preference',
            'Request Verizon local preference 120.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
        '701:9999': (
            'Policy signal',
            'Request traffic blackholing at Verizon edges; eBGP multihop prerequisite.',
            'https://onestep.net/communities/as701/',
            'Archived vendor document',
        ),
    },
    # AS31133 — PJSC MegaFon
    '31133': {
        '31133:240': (
            'Local preference',
            'Request local preference 240 for backup.',
            'https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '31133:250': (
            'Local preference',
            'Request transit-equivalent local preference 250.',
            'https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '31133:270': (
            'Local preference',
            'Request peer-equivalent local preference 270.',
            'https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '31133:999': (
            'Policy signal',
            'Request traffic blackholing.',
            'https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '31133:1000': (
            'Informational',
            'Route learned in the Russian Federation.',
            'https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
        '31133:1301': (
            'Informational',
            'Route learned in New York.',
            'https://rest.db.ripe.net/search.json?query-string=AS31133&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
    },
    # AS20485 — Joint Stock Company TransTeleCom
    '20485': {
        '20485:51010': (
            'Informational',
            "Don't announce to Megafon AS31133 in Russia.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:51011': (
            'AS path prepending',
            'One prepend Megafon in Russia.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:51012': (
            'AS path prepending',
            'Two prepend to Megafon in Russia.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:51013': (
            'AS path prepending',
            'Three prepend to Megafon in Russia.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:51030': (
            'Informational',
            "Don't announce to Vimpelcom AS3216 in Russia.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:51040': (
            'Informational',
            "Don't announce to MTS AS8359 in Russia.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:52010': (
            'Informational',
            "Don't announce to Megafon AS31133 in Europe.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:52011': (
            'AS path prepending',
            'One prepend Megafon in Europe.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:52012': (
            'AS path prepending',
            'Two prepend to Megafon in Europe.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:52013': (
            'AS path prepending',
            'Three prepend to Megafon in Europe.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:52030': (
            'Informational',
            "Don't announce to Vimpelcom AS3216 in Europe.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:52040': (
            'Informational',
            "Don't announce to MTS AS8359 in Europe.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:53010': (
            'Informational',
            "Don't announce to Megafon AS31133 in Asia.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:53011': (
            'AS path prepending',
            'One prepend Megafon in Asia.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:53012': (
            'AS path prepending',
            'Two prepend to Megafon in Asia.',
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:53030': (
            'Informational',
            "Don't announce to Vimpelcom AS3216 in Asia.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:53040': (
            'Informational',
            "Don't announce to MTS AS8359 in Asia.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:54010': (
            'Informational',
            "Don't announce to Megafon AS31133 in America.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:54030': (
            'Informational',
            "Don't announce to Vimpelcom AS3216 in America.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:54040': (
            'Informational',
            "Don't announce to MTS AS8359 in America.",
            'https://bgp.tools/communities/20485',
            'Public catalog',
        ),
        '20485:65535': (
            'Policy signal',
            'Request traffic blackholing.',
            'https://rest.db.ripe.net/search.json?query-string=AS20485&type-filter=aut-num&source=ripe-nonauth&source=ripe',
            'Operator documentation',
        ),
    },
    # AS33891 — Core-Backbone GmbH
    '33891': {
        '33891:1009': (
            'Informational',
            'Learned from TELIA Transit.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:1019': (
            'Informational',
            'Learned from LEVEL3 Transit.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:1029': (
            'Informational',
            'Learned from DTAG Transit.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:1039': (
            'Informational',
            'Learned from GTT Transit.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:1049': (
            'Informational',
            'Learned from TISPARKLE Transit.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2019': (
            'Informational',
            'Learned from NETCOLOGNE PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2029': (
            'Informational',
            'Learned from RDSNET PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2039': (
            'Informational',
            'Learned from VODAFONE PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2049': (
            'Informational',
            'Learned from KABELDE PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2059': (
            'Informational',
            'Learned from TELEFONICA PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2069': (
            'Informational',
            'Learned from KPN PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2079': (
            'Informational',
            'Learned from MNET PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2089': (
            'Informational',
            'Learned from BT PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2099': (
            'Informational',
            'Learned from FACEBOOK PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2109': (
            'Informational',
            'Learned from LEASEWEB PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2119': (
            'Informational',
            'Learned from VERSATEL PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2129': (
            'Informational',
            'Learned from LIWEST PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2139': (
            'Informational',
            'Learned from TDC PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2149': (
            'Informational',
            'Learned from TWITCH PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:2159': (
            'Informational',
            'Learned from ROSTELECOM PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:33890': (
            'Policy signal',
            'Blackhole Community.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:33891': (
            'Informational',
            'Learned from Core-Backbone 33891.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:33892': (
            'Informational',
            'Learned from Customers/Downstreams.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:33893': (
            'Informational',
            'Learned from Private+Public peering.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
        '33891:33900': (
            'Informational',
            'Learned from PNI.',
            'https://bgp.tools/communities/33891',
            'Public catalog',
        ),
    },
    # AS57304 — JSC "RetnNet"
    '57304': {
        '57304:0': (
            'Informational',
            'Downstream route.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:666': (
            'Policy signal',
            'Request traffic blackholing.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:57304': (
            'Informational',
            'Peer route.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:65530': (
            'AS path prepending',
            'Request 0 AS prepends to all peers.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:65531': (
            'AS path prepending',
            'Request 1 AS prepends to all peers.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:65532': (
            'AS path prepending',
            'Request 2 AS prepends to all peers.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:65533': (
            'AS path prepending',
            'Request 3 AS prepends to all peers.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:65534': (
            'AS path prepending',
            'Request 4 AS prepends to all peers.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
        '57304:65535': (
            'Informational',
            'Request customer-only export.',
            'https://lg.retn.ru/bgp-communities.html',
            'Operator documentation',
        ),
    },
    # AS6830 — Liberty Global Europe Holding B.V.
    '6830': {
        '6830:6830': (
            'Informational',
            'Liberty Global (Aorta): Non-residential.',
            'https://bgp.tools/communities/6830',
            'Public catalog',
        ),
        '6830:11000': (
            'Informational',
            'Residential customers: more specific route.',
            'https://bgp.tools/communities/6830',
            'Public catalog',
        ),
        '6830:12000': (
            'Informational',
            'Residential customers: aggregated route.',
            'https://bgp.tools/communities/6830',
            'Public catalog',
        ),
        '6830:13000': (
            'Informational',
            'BGP Customers.',
            'https://bgp.tools/communities/6830',
            'Public catalog',
        ),
        '6830:16000': (
            'Informational',
            'Learned from IX peers.',
            'https://bgp.tools/communities/6830',
            'Public catalog',
        ),
        '6830:17000': (
            'Informational',
            'Learned from private peers.',
            'https://bgp.tools/communities/6830',
            'Public catalog',
        ),
    },
    # AS7018 — AT&T Enterprises, LLC
    '7018': {
        '7018:25': (
            'Export restriction',
            'Tag only to send to customers.',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
        '7018:70': (
            'Local preference',
            'Set local pref to Full Backup (70).',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
        '7018:80': (
            'Local preference',
            'Set local pref to Peer (80).',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
        '7018:90': (
            'Local preference',
            'Set local pref to Local Backup (90).',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
        '7018:2000': (
            'Informational',
            'Inform Customer.',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
        '7018:2500': (
            'Informational',
            'Inform Customer Exclusive Route.',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
        '7018:5000': (
            'Informational',
            'Inform Peer.',
            'https://bgp.tools/communities/7018',
            'Public catalog',
        ),
    },
    # AS20764 — CJSC RASCOM
    '20764': {
        '20764:1200': (
            'Export restriction',
            'Request no export toward Russian transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1201': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward Russian transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1202': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward Russian transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1204': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward Russian transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1300': (
            'Export restriction',
            'Request no export toward global transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1301': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward global transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1302': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward global transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1304': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward global transit providers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1320': (
            'Export restriction',
            'Request no export toward Level3.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1321': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward Level3.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1322': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward Level3.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1324': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward Level3.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1330': (
            'Export restriction',
            'Request no export toward Cogent.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1331': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward Cogent.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1332': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward Cogent.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1334': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward Cogent.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1340': (
            'Export restriction',
            'Request no export toward Sparkle.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1341': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward Sparkle.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1342': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward Sparkle.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1344': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward Sparkle.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1350': (
            'Export restriction',
            'Request no export toward PCCW.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1351': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward PCCW.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1352': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward PCCW.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1354': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward PCCW.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1500': (
            'Export restriction',
            'Request no export toward European peers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1501': (
            'AS path prepending',
            'Request 1 AS20764 prepends toward European peers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1502': (
            'AS path prepending',
            'Request 2 AS20764 prepends toward European peers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:1504': (
            'AS path prepending',
            'Request 4 AS20764 prepends toward European peers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:2030': (
            'Local preference',
            'Request minimum local preference.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:2050': (
            'Local preference',
            'Request local preference below transit.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:2070': (
            'Local preference',
            'Request local preference below peers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:2090': (
            'Local preference',
            'Request local preference below direct customers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:3000': (
            'Informational',
            'International peer or upstream route, exported to customers.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
        '20764:6666': (
            'Policy signal',
            'Request blackholing for an IPv4 /32 host route.',
            'https://noc.rascom.ru/communities_en.html',
            'Operator documentation',
        ),
    },
}

for operator_tags in OPERATOR_TAGS.values():
    for community, (category, remark, source, source_type) in operator_tags.items():
        if community not in KNOWN:
            if source_type != "Operator documentation":
                remark = f"{source_type}. {remark}"
            KNOWN[community] = (category, remark, source)


def canonical_community(code):
    value = code.removeprefix("large:")
    if not re.fullmatch(r"[0-9]+:[0-9]+(?::[0-9]+)?", value):
        return code
    parts = list(map(int, value.split(":")))
    limit = 65535 if len(parts) == 2 else 4294967295
    if any(part > limit for part in parts):
        return code
    return ":".join(map(str, parts))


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
        custom[canonical_community(code)] = (entry["category"], entry["remark"], entry["source"])
    return custom


def create_decoder(state_dir: Path):
    catalog = {**load_custom(state_dir / "communities.json"), **KNOWN}

    @lru_cache(maxsize=512)
    def decode(raw):
        notes = []
        for code in dict.fromkeys(raw.split()):
            lookup = canonical_community(code)
            if lookup in catalog:
                category, remark, source = catalog[lookup]
            else:
                category, remark, source = "Unknown", "No documented meaning in this catalog.", ""
            notes.append({"code": code, "category": category, "remark": remark, "source": source})
        return notes

    return decode
