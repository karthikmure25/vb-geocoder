"""Geocode new or changed addresses with the US Census Geocoder and save to SQL Server."""
import argparse
import hashlib
import logging
import os
import re
import sys
import time
from pathlib import Path

import requests

URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
CONN = os.getenv("GEOCODER_DB") or (
    "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost\\SQLEXPRESS;"
    "DATABASE=VBGeocoder;Trusted_Connection=yes;TrustServerCertificate=yes"
)
# Spellings the Census returns abbreviated, so they don't count as mismatches
ABBREV = {"BOULEVARD": "BLVD", "DRIVE": "DR", "ROAD": "RD", "PARKWAY": "PKWY",
          "TRAIL": "TRL", "CRESCENT": "CRES", "STREET": "ST", "AVENUE": "AVE",
          "COURT": "CT", "LANE": "LN", "NORTH": "N", "SOUTH": "S",
          "EAST": "E", "WEST": "W"}


def normalize(text):
    words = re.sub(r"[^A-Z0-9 ]", " ", text.upper()).split()
    return " ".join(ABBREV.get(w, w) for w in words)


def address_hash(street, city, state, zip_code):
    key = "|".join(" ".join(p.upper().split()) for p in (street, city, state, zip_code))
    return hashlib.sha256(key.encode()).hexdigest()


def result(status, reason=None, match=None):
    coords = match["coordinates"] if match else {}
    return {"status": status, "reason": reason,
            "lat": coords.get("y"), "lon": coords.get("x"),
            "matched": match["matchedAddress"] if match else None}


def classify(street, city, state, zip_code, matches):
    """Turn the API's addressMatches list into a status and coordinates."""
    if not matches:
        return result("NO_MATCH", "Census returned no match")
    if len(matches) > 1:
        options = "; ".join(m["matchedAddress"] for m in matches)
        return result("TIE", f"{len(matches)} possible matches: {options}"[:400])
    match = matches[0]
    parts = [p.strip() for p in match["matchedAddress"].split(",")]
    if len(parts) != 4:
        return result("REVIEW", "Unexpected matched address format", match)
    sent = (street, city, state, zip_code[:5])
    diffs = [f"{label}: sent '{a}', got '{b}'"
             for label, a, b in zip(("street", "city", "state", "zip"), sent, parts)
             if normalize(a) != normalize(b)]
    if diffs:
        return result("REVIEW", "; ".join(diffs)[:400], match)
    return result("MATCHED", match=match)


def geocode(street, city, state, zip_code, attempts=3):
    params = {"address": f"{street}, {city}, {state} {zip_code}",
              "benchmark": "Public_AR_Current", "format": "json"}
    for attempt in range(1, attempts + 1):
        try:
            response = requests.get(URL, params=params, timeout=30)
            response.raise_for_status()
            matches = response.json()["result"]["addressMatches"]
            return classify(street, city, state, zip_code, matches)
        except (requests.RequestException, ValueError, KeyError) as exc:
            if attempt == attempts:
                return result("ERROR", f"API call failed: {exc}"[:400])
            time.sleep(2 ** attempt)


def save(cursor, address_id, digest, r):
    values = (digest, r["status"], r["lat"], r["lon"], r["matched"], r["reason"])
    cursor.execute(
        "UPDATE dbo.AddressGeocode SET AddressHash=?, Status=?, Latitude=?, Longitude=?, "
        "MatchedAddress=?, FlagReason=?, GeocodedAtUtc=SYSUTCDATETIME() WHERE AddressId=?",
        *values, address_id)
    if cursor.rowcount == 0:
        cursor.execute(
            "INSERT INTO dbo.AddressGeocode (AddressHash, Status, Latitude, Longitude, "
            "MatchedAddress, FlagReason, AddressId) VALUES (?,?,?,?,?,?,?)",
            *values, address_id)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--force", action="store_true", help="re-geocode every address")
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.StreamHandler(),
                  logging.FileHandler(Path(__file__).with_name("geocode.log"))])

    import pyodbc  # imported here so the tests run without an ODBC driver

    conn = pyodbc.connect(CONN)
    cursor = conn.cursor()
    rows = cursor.execute(
        "SELECT s.AddressId, s.Street, s.City, s.State, s.Zip, g.AddressHash, g.Status "
        "FROM dbo.SourceAddress s LEFT JOIN dbo.AddressGeocode g "
        "ON g.AddressId = s.AddressId").fetchall()

    done = errors = 0
    for address_id, street, city, state, zip_code, old_hash, old_status in rows:
        digest = address_hash(street, city, state, zip_code)
        # New rows have no hash; ERROR rows are retried on the next run
        if not args.force and digest == old_hash and old_status != "ERROR":
            continue
        r = geocode(street, city, state, zip_code)
        save(cursor, address_id, digest, r)
        conn.commit()
        done += 1
        errors += r["status"] == "ERROR"
        logging.info("%s %s: %s %s", address_id, street, r["status"], r["reason"] or "")
        time.sleep(0.5)  # be polite to a free service

    logging.info("Processed %d, skipped %d, errors %d", done, len(rows) - done, errors)
    conn.close()
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
