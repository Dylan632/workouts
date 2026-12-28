"""Strava web-sync: pull activities via Strava's web endpoints (JWT session).

Why this exists:
    The Strava API application (OAuth2) can be in an "inactive" state, causing
    every REST API request to return 403. The web endpoints (training_activities
    list + per-activity streams) still work with a logged-in session (the
    strava_remember_token JWT), so this script syncs data through those instead.

Endpoints used (both verified working with a JWT session cookie):
    GET /athlete/training_activities?page=N   -> paginated activity list
    GET /activities/{id}/streams              -> per-activity streams (latlng, heartrate, ...)

Usage:
    python run_page/strava_web_sync.py <jwt> [--days 60] [--only-run]
    # jwt = value of the strava_remember_token cookie (from the browser)
"""

import argparse
import base64
import datetime
import json
import os
import re
import sys
import time
import uuid

import requests

from config import (
    BEST_EFFORTS_FILE,
    JSON_FILE,
    MIN_OTHER_WORKOUT_SECONDS,
    MIN_RIDE_DISTANCE_METERS,
    MIN_RUN_DISTANCE_METERS,
    MIN_WALK_DISTANCE_METERS,
    MIN_WEIGHT_TRAINING_SECONDS,
    SQL_FILE,
    TYPE_DICT,
    WORKOUT_RAW_TYPES,
    run_map,
    start_point,
)
from generator.db import Activity, init_db, update_or_create_activity
from stravaweblib import WebClient

# Nominatim reverse-geocoding (used by update_or_create_activity for
# location_country) can hang indefinitely on a slow network. Give it a global
# timeout so the web sync never blocks forever on a single activity.
try:
    import geopy.geocoders

    geopy.geocoders.options.default_timeout = 10
except Exception:
    pass

TRAINING_ACTIVITIES_URL = (
    "https://www.strava.com/athlete/training_activities"
    "?keywords=&sport_type=&tags=&commute=&private_activities=&trainer=&gear="
    "&search_session_id={sid}&new_activity_only=false&page={page}"
)
TRAINING_PAGE_URL = "https://www.strava.com/athlete/training"
SIDEBAR_COMPARISON_URL = (
    "https://www.strava.com/athletes/{athlete_id}"
    "/profile_sidebar_comparison?hl=en-US"
)
STREAMS_URL = "https://www.strava.com/activities/{aid}/streams"

BEST_EFFORT_KEYS = ("5K", "10K", "Half Marathon", "Marathon")
BEST_EFFORT_LABEL_MAP = {
    "5k": "5K",
    "10k": "10K",
    "half-marathon": "Half Marathon",
    "half marathon": "Half Marathon",
    "marathon": "Marathon",
}

# Keep the list-call header set that the web client needs to return JSON models.
LIST_HEADERS = {
    "accept": "text/javascript, application/javascript, application/ecmascript, application/x-ecmascript",
    "x-requested-with": "XMLHttpRequest",
}
RUN_SPORT_TYPES = ("Run", "VirtualRun", "TrailRun")
RIDE_SPORT_TYPES = (
    "Ride",
    "EBikeRide",
    "GravelRide",
    "MountainBikeRide",
    "VirtualRide",
)
WALK_SPORT_TYPES = ("Walk",)
HIKE_SPORT_TYPES = ("Hike",)
SWIM_SPORT_TYPES = ("Swim",)
ALLOWED_SPORT_TYPES = (
    RUN_SPORT_TYPES
    + RIDE_SPORT_TYPES
    + WALK_SPORT_TYPES
    + HIKE_SPORT_TYPES
    + SWIM_SPORT_TYPES
    + WORKOUT_RAW_TYPES
)


def jwt_expiry(jwt):
    """Return (expires_at_unix, days_left) for a strava_remember_token JWT.

    Returns (None, None) if the token cannot be decoded.
    """
    try:
        payload = jwt.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        data = json.loads(base64.urlsafe_b64decode(payload))
        exp = data.get("exp")
        if not exp:
            return None, None
        days_left = (exp - time.time()) / 86400.0
        return exp, days_left
    except Exception:
        return None, None


def _check_jwt(jwt, warn_days=7):
    """Pre-flight check of the strava_remember_token.

    Raises SystemExit with a clear message when the token is already expired,
    and prints a warning when it will expire soon.
    """
    exp, days_left = jwt_expiry(jwt)
    if exp is None:
        print(
            "WARNING: could not decode strava_remember_token JWT; "
            "cannot determine expiry. Assuming it is still valid."
        )
        return
    if days_left is not None and days_left <= 0:
        print(
            "\nERROR: strava_remember_token has EXPIRED "
            f"({datetime.datetime.fromtimestamp(exp).isoformat()}).\n"
            "Strava web login uses an email one-time-code and cannot be "
            "refreshed automatically.\n"
            "To fix:\n"
            "  1. Log in to strava.com in your browser.\n"
            "  2. Copy the value of the 'strava_remember_token' cookie.\n"
            "  3. Update the STRAVA_JWT secret (see scripts/refresh_strava_jwt.sh).\n"
        )
        sys.exit(2)
    if days_left is not None and days_left <= warn_days:
        print(
            f"WARNING: strava_remember_token expires in {days_left:.1f} day(s) "
            f"({datetime.datetime.fromtimestamp(exp).isoformat()}). "
            "Consider refreshing it soon."
        )


def _polyline_encode(latlng_list):
    """Encode [[lat, lng], ...] into a Google encoded polyline (matches stravalib)."""
    if not latlng_list:
        return ""
    out = ""
    prev_lat = prev_lng = 0
    for lat, lng in latlng_list:
        lat5 = round(lat * 1e5)
        lng5 = round(lng * 1e5)
        for val in (lat5 - prev_lat, lng5 - prev_lng):
            val = (val << 1) ^ (val >> 31)
            while val >= 0x20:
                out += chr((0x20 | (val & 0x1F)) + 63)
                val >>= 5
            out += chr(val + 63)
        prev_lat, prev_lng = lat5, lng5
    return out


class WebActivity:
    """Lightweight adapter exposing the attributes update_or_create_activity needs.

    Takes a raw dict from the training_activities list endpoint plus an optional
    streams dict (from the per-activity streams endpoint) to fill in polyline,
    heartrate and location fields.
    """

    def __init__(self, raw, streams=None):
        self.id = int(raw["id"])
        self.name = raw.get("name", "")
        raw_type = (
            raw.get("sport_type") or raw.get("activity_type_display_name") or "Workout"
        )
        self.type = raw_type
        # subtype mirrors type (some generators/db layers read it, e.g. running_page)
        self.subtype = self.type
        # distance in meters
        self.distance = float(raw.get("distance_raw") or 0.0)
        # moving_time as timedelta (DB column is Interval)
        moving_secs = int(raw.get("moving_time_raw") or 0)
        self.moving_time = datetime.timedelta(seconds=moving_secs)
        elapsed_secs = int(raw.get("elapsed_time_raw") or 0) or moving_secs
        self.elapsed_time = datetime.timedelta(seconds=elapsed_secs)
        self.start_date = raw.get("start_time", "")
        # start_date_local_raw is a Unix timestamp -> local date string
        self.start_date_local = _fmt_local_date(raw.get("start_date_local_raw"))
        self.elevation_gain = raw.get("elevation_gain_raw") or 0.0
        self.source = "strava"

        # average_speed (m/s). Guard against zero moving time.
        self.average_speed = (self.distance / moving_secs) if moving_secs else 0.0

        # Fields only resolvable from the streams payload.
        self.average_heartrate = None
        self.summary_polyline = ""
        self.start_latlng = None
        if streams:
            hr = streams.get("heartrate")
            if hr:
                vals = [h for h in hr if h is not None]
                if vals:
                    self.average_heartrate = sum(vals) / len(vals)
            latlng = streams.get("latlng")
            if latlng:
                self.summary_polyline = _polyline_encode(latlng)
                self.start_latlng = start_point(latlng[0][0], latlng[0][1])

        # map attribute used by update_or_create_activity
        self.map = run_map(self.summary_polyline)


def _fmt_local_date(ts):
    """Unix timestamp (already offset to local wall time) -> 'YYYY-MM-DD HH:MM:SS'."""
    if not ts:
        return ""
    dt = datetime.datetime.fromtimestamp(int(ts), tz=datetime.timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def _find_existing_non_strava_match(session, act, window_secs=300):
    """Return an equivalent non-Strava Activity if one exists, else None."""
    if not act.start_date_local:
        return None
    try:
        target_dt = datetime.datetime.strptime(
            act.start_date_local, "%Y-%m-%d %H:%M:%S"
        )
    except ValueError:
        return None
    mapped_type = TYPE_DICT.get(act.type, act.type)
    if mapped_type in ("Run", "VirtualRun"):
        match_types = ("Run", "VirtualRun")
    else:
        match_types = (mapped_type,)
    candidates = session.query(Activity).filter(Activity.type.in_(match_types)).all()
    for existing in candidates:
        if existing.source == "strava":
            continue
        try:
            existing_dt = datetime.datetime.strptime(
                existing.start_date_local, "%Y-%m-%d %H:%M:%S"
            )
        except (TypeError, ValueError):
            continue
        if abs((target_dt - existing_dt).total_seconds()) > window_secs:
            continue
        if act.distance > 0 and (existing.distance or 0) > 0:
            ratio = act.distance / existing.distance
            if ratio < 0.85 or ratio > 1.15:
                continue
        return existing
    return None


TRANSIENT_HTTP_CODES = (429, 500, 502, 503, 504)
GPS_SPORT_TYPES = ("Run", "VirtualRun", "Trail Run", "Ride", "Hike", "Walk", "Swim")


def _fetch_json(client, url, **extra_headers):
    for attempt in range(5):
        try:
            resp = client._session.get(
                url, headers={**LIST_HEADERS, **extra_headers}, timeout=30
            )
        except requests.RequestException as e:
            if attempt < 4:
                wait_secs = 3 * (attempt + 1)
                print(
                    f"  network error on list page ({e}), retrying in {wait_secs}s..."
                )
                time.sleep(wait_secs)
                continue
            raise
        if resp.status_code in TRANSIENT_HTTP_CODES and attempt < 4:
            wait_secs = (
                15 * (attempt + 1) if resp.status_code == 429 else 3 * (attempt + 1)
            )
            print(
                f"  HTTP {resp.status_code} on list page, retrying in {wait_secs}s..."
            )
            time.sleep(wait_secs)
            continue
        resp.raise_for_status()
        return resp.json()
    return {}


# Headers the per-activity streams endpoint requires (403 without the CSRF token).
STREAM_HEADERS = {
    "x-requested-with": "XMLHttpRequest",
    "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36",
}


def _fetch_streams(client, aid):
    csrf = client.csrf  # dict like {'authenticity_token': '...'}
    headers = dict(STREAM_HEADERS)
    headers["referer"] = f"https://www.strava.com/activities/{aid}"
    # x-csrf-token is the value of the authenticity_token param
    if csrf:
        headers["x-csrf-token"] = list(csrf.values())[0]
    for attempt in range(5):
        try:
            resp = client._session.get(
                STREAMS_URL.format(aid=aid), headers=headers, timeout=30
            )
        except requests.RequestException as e:
            if attempt < 4:
                wait_secs = 3 * (attempt + 1)
                print(f"  network error on {aid} ({e}), retrying in {wait_secs}s...")
                time.sleep(wait_secs)
                continue
            print(f"  streams fail {aid}: {e}")
            return {}, False
        if resp.status_code == 404:
            return {}, True
        if resp.status_code in TRANSIENT_HTTP_CODES and attempt < 4:
            wait_secs = (
                15 * (attempt + 1) if resp.status_code == 429 else 3 * (attempt + 1)
            )
            print(f"  HTTP {resp.status_code} on {aid}, retrying in {wait_secs}s...")
            time.sleep(wait_secs)
            continue
        try:
            resp.raise_for_status()
            return resp.json(), True
        except Exception as e:
            print(f"  streams fail {aid}: {e}")
            return {}, False
    return {}, False


def _is_jwt(token):
    return token.count(".") == 2 and token.startswith("eyJ")


class _SessionWebClient:
    """Minimal Strava web client backed by a _strava4_session cookie."""

    def __init__(self, session_cookie):
        self._session = requests.Session()
        self._session.headers.update({"User-Agent": STREAM_HEADERS["user-agent"]})
        self._session.cookies.set(
            "_strava4_session",
            session_cookie,
            domain=".strava.com",
            path="/",
        )
        resp = self._session.get(TRAINING_PAGE_URL, allow_redirects=True, timeout=30)
        if resp.status_code != 200 or "/login" in resp.url:
            raise RuntimeError(
                "Strava _strava4_session cookie is invalid or expired; "
                "please refresh STRAVA_JWT."
            )
        csrf_match = re.search(r'name="csrf-token"[^>]*content="([^"]+)"', resp.text)
        if not csrf_match:
            csrf_match = re.search(
                r'content="([^"]+)"[^>]*name="csrf-token"', resp.text
            )
        self.csrf = {"authenticity_token": csrf_match.group(1)} if csrf_match else {}


def run_strava_web_sync(jwt, days=7, only_run=False):
    token = (jwt or "").strip()
    if _is_jwt(token):
        _check_jwt(token)
        client = WebClient(jwt=token)
        print("Web login ok")
    else:
        client = _SessionWebClient(token)
        print("Web login ok (_strava4_session)")

    session = init_db(SQL_FILE)
    cutoff = time.time() - days * 86400

    skip_existing = days > 30
    existing_strava_ids = set()
    if skip_existing:
        for row in (
            session.query(
                Activity.run_id,
                Activity.type,
                Activity.distance,
                Activity.summary_polyline,
            )
            .filter(Activity.source == "strava")
            .all()
        ):
            rid, act_type, dist, poly = row
            has_track = len(poly or "") > 20
            needs_gps = act_type in GPS_SPORT_TYPES and (dist or 0) > 0
            if has_track or not needs_gps:
                existing_strava_ids.add(rid)

    # search_session_id: web client needs a fresh one
    sid = str(uuid.uuid4())

    page = 1
    total_fetched = 0
    while True:
        data = _fetch_json(client, TRAINING_ACTIVITIES_URL.format(sid=sid, page=page))
        models = data.get("models") or []
        if not models:
            break
        for raw in models:
            ts = raw.get("start_date_local_raw")
            if ts and ts < cutoff:
                # List is newest-first, so once we pass the cutoff the rest are older.
                return _finalize(session, total_fetched, client=client)
            if only_run and raw.get("sport_type") != "Run":
                continue
            sport_type = raw.get("sport_type")
            if sport_type not in ALLOWED_SPORT_TYPES:
                continue
            distance_raw = float(raw.get("distance_raw") or 0)
            if (
                sport_type in RUN_SPORT_TYPES
                and distance_raw <= MIN_RUN_DISTANCE_METERS
            ):
                continue
            if sport_type == "Walk" and distance_raw <= MIN_WALK_DISTANCE_METERS:
                continue
            if (
                sport_type in RIDE_SPORT_TYPES
                and distance_raw < MIN_RIDE_DISTANCE_METERS
            ):
                continue
            moving_time_raw = int(raw.get("moving_time_raw") or 0)
            if (
                sport_type == "WeightTraining"
                and moving_time_raw <= MIN_WEIGHT_TRAINING_SECONDS
            ):
                continue
            if (
                sport_type in WORKOUT_RAW_TYPES
                and sport_type != "WeightTraining"
                and moving_time_raw <= MIN_OTHER_WORKOUT_SECONDS
            ):
                continue
            if skip_existing and int(raw["id"]) in existing_strava_ids:
                sys.stdout.write(".")
                sys.stdout.flush()
                continue
            _sync_one(client, session, raw, polite_delay=0.5 if skip_existing else 0.0)
            total_fetched += 1
        total = data.get("total", 0)
        if page * 20 >= total:
            break
        page += 1
        time.sleep(1.0 if skip_existing else 0.3)  # be gentle with rate limits

    return _finalize(session, total_fetched, client=client)


def _sync_one(client, session, raw, polite_delay=0.0):
    aid = int(raw["id"])
    preview = WebActivity(raw)
    existing = _find_existing_non_strava_match(session, preview)
    if existing is not None and existing.source != "Keep":
        sys.stdout.write("s")
        sys.stdout.flush()
        return
    if polite_delay > 0:
        time.sleep(polite_delay)
    streams, streams_ok = _fetch_streams(client, aid)
    if not streams_ok:
        sys.stdout.write("x")
        sys.stdout.flush()
        return
    act = WebActivity(raw, streams)
    if existing is not None:
        keep_has_track = len(existing.summary_polyline or "") > 20
        strava_has_track = len(act.summary_polyline or "") > 20
        if keep_has_track and not strava_has_track:
            sys.stdout.write("k")
            sys.stdout.flush()
            return
        session.delete(existing)
        session.flush()
        update_or_create_activity(session, act)
        session.commit()
        sys.stdout.write("R")
        sys.stdout.flush()
        return
    created = update_or_create_activity(session, act)
    session.commit()
    sys.stdout.write("+" if created else ".")
    sys.stdout.flush()


def _parse_strava_duration(text):
    """Parse Strava duration strings ('2:43:18', '54:48', '51s') into seconds."""
    cleaned = text.strip()
    if not cleaned:
        return None
    if cleaned.endswith("s") and cleaned[:-1].isdigit():
        return int(cleaned[:-1])
    parts = cleaned.split(":")
    if not all(p.isdigit() for p in parts):
        return None
    nums = [int(p) for p in parts]
    if len(nums) == 3:
        return nums[0] * 3600 + nums[1] * 60 + nums[2]
    if len(nums) == 2:
        return nums[0] * 60 + nums[1]
    if len(nums) == 1:
        return nums[0]
    return None


def _extract_run_sidebar_block(html):
    """Return the HTML block for the Run tab inside profile_sidebar_comparison."""
    tab_match = re.search(
        r"<button[^>]*sport-(\d+)-tab[^>]*title=[\x27\x22]Run[\x27\x22]",
        html,
        re.IGNORECASE,
    )
    if not tab_match:
        tab_match = re.search(
            r"<button[^>]*sport-(\d+)-tab[^>]*>.*?icon-run.*?</button>",
            html,
            re.IGNORECASE | re.DOTALL,
        )
    if not tab_match:
        return None
    sport_idx = tab_match.group(1)

    div_pattern = re.compile(
        r"<div[^>]*class=[\x27\x22][^\x27\x22]*"
        r"\bsport-(\d+)\b[^\x27\x22]*[\x27\x22][^>]*>",
        re.IGNORECASE,
    )
    div_matches = list(div_pattern.finditer(html))
    for i, match in enumerate(div_matches):
        if match.group(1) == sport_idx:
            start = match.start()
            if i + 1 < len(div_matches):
                end = div_matches[i + 1].start()
            else:
                end = len(html)
            return html[start:end]
    return None


def _parse_best_efforts_html(html):
    """Extract Strava official Run Best Efforts from profile sidebar HTML."""
    run_block = _extract_run_sidebar_block(html)
    if not run_block:
        return None
    section_idx = run_block.find("definition-best-efforts")
    if section_idx < 0:
        section_idx = run_block.find("Best Efforts")
    if section_idx < 0:
        return None
    end_idx = run_block.find("</tbody>", section_idx)
    if end_idx > section_idx:
        section = run_block[section_idx:end_idx]
    else:
        section = run_block[section_idx:]

    efforts = {k: None for k in BEST_EFFORT_KEYS}
    row_pattern = re.compile(
        r"<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>\s*"
        r'<a[^>]*href="/activities/(\d+)[^"]*"[^>]*>(.*?)</a>\s*</td>\s*</tr>',
        re.IGNORECASE | re.DOTALL,
    )
    matched_any = False
    for label_raw, aid_str, time_raw in row_pattern.findall(section):
        label = re.sub(r"<[^>]+>", "", label_raw).strip()
        time_text = re.sub(r"<[^>]+>", "", time_raw).strip()
        key = BEST_EFFORT_LABEL_MAP.get(label.lower())
        if not key:
            continue
        secs = _parse_strava_duration(time_text)
        if secs is None:
            continue
        efforts[key] = {
            "label": label,
            "time": time_text,
            "seconds": secs,
            "activity_id": int(aid_str),
        }
        matched_any = True

    return efforts if matched_any else None


def _fetch_athlete_id(client):
    """Discover the logged-in Strava athlete ID from the training page."""
    resp = client._session.get(TRAINING_PAGE_URL, timeout=30)
    resp.raise_for_status()
    html = resp.text
    patterns = (r"athlete_id[\x27\x22]?\s*[:=]\s*(\d+)", r"/athletes/(\d+)")
    for pattern in patterns:
        match = re.search(pattern, html)
        if match:
            return match.group(1)
    return None


def _sync_best_efforts(client):
    """Fetch Strava official Run Best Efforts and write best_efforts.json.

    Failures are non-fatal so existing best_efforts.json is preserved and
    activity sync never breaks if Strava changes its sidebar markup.
    """
    try:
        athlete_id = _fetch_athlete_id(client)
        if not athlete_id:
            print("WARNING: could not determine Strava athlete_id; skipping PR sync.")
            return False
        resp = client._session.get(
            SIDEBAR_COMPARISON_URL.format(athlete_id=athlete_id),
            headers={"x-requested-with": "XMLHttpRequest"},
            timeout=30,
        )
        resp.raise_for_status()
        efforts = _parse_best_efforts_html(resp.text)
        if not efforts:
            print("WARNING: Strava Best Efforts table not found; keeping existing PRs.")
            return False
        payload = {
            "source": "strava",
            "updated_at": datetime.datetime.now(datetime.timezone.utc).strftime(
                "%Y-%m-%dT%H:%M:%SZ"
            ),
            "efforts": efforts,
        }
        with open(BEST_EFFORTS_FILE, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
            f.write("\n")
        summary = ", ".join(
            f"{k}={v['time']}" for k, v in efforts.items() if v is not None
        )
        print(f"Best Efforts synced ({summary})")
        return True
    except Exception as e:
        print(f"WARNING: failed to sync Strava Best Efforts ({e}); keeping existing.")
        return False


def _finalize(session, count, client=None):
    from generator import Generator

    gen = Generator(SQL_FILE)
    activities_list = gen.loadForMapping()
    with open(JSON_FILE, "w") as f:
        json.dump(activities_list, f, indent=0)
    if client is not None:
        _sync_best_efforts(client)
    print(f"\nDone: {count} activities synced.")
    return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Sync Strava activities via web endpoints (JWT session)."
    )
    parser.add_argument("jwt", help="Strava strava_remember_token JWT cookie value")
    parser.add_argument(
        "--days", type=int, default=7, help="number of days to look back (default: 7)"
    )
    parser.add_argument(
        "--only-run",
        dest="only_run",
        action="store_true",
        help="only sync Run activities",
    )
    options = parser.parse_args()
    run_strava_web_sync(options.jwt, days=options.days, only_run=options.only_run)
