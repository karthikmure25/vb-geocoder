from unittest.mock import patch

import requests

import geocode as g

SENT = ("936 Independence Boulevard", "Virginia Beach", "VA", "23455")
GOOD = {"matchedAddress": "936 INDEPENDENCE BLVD, VIRGINIA BEACH, VA, 23455",
        "coordinates": {"x": -76.1, "y": 36.8}}  # made-up coordinates


def test_statuses():
    assert g.classify(*SENT, [GOOD])["status"] == "MATCHED"
    assert g.classify(*SENT, [])["status"] == "NO_MATCH"
    assert g.classify(*SENT, [GOOD, GOOD])["status"] == "TIE"
    assert g.classify(*SENT[:3], "23462", [GOOD])["status"] == "REVIEW"


def test_lat_lon_order():
    r = g.classify(*SENT, [GOOD])
    assert (r["lat"], r["lon"]) == (36.8, -76.1)


def test_hash_detects_real_changes_only():
    assert g.address_hash(*SENT) == g.address_hash("936  independence boulevard", *SENT[1:])
    assert g.address_hash(*SENT) != g.address_hash("937 Independence Boulevard", *SENT[1:])


def test_api_failure_is_flagged():
    with patch.object(g.requests, "get", side_effect=requests.ConnectionError("down")), \
         patch.object(g.time, "sleep"):
        assert g.geocode(*SENT)["status"] == "ERROR"
