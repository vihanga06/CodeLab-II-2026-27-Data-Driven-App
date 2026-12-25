import datetime
import json
import os
import threading
from http.client import HTTPException
import urllib.error
import urllib.request

from models import PARKS_URL, PARK_QUEUES_URL, RideItem, ThemePark


# All four pages share this client and the same copy of the last good replies.
class QueueApiClient:
    def __init__(self, cacheFile):
        # The park check and Day Pass refresh can finish at the same time.
        self.cacheLock = threading.Lock()
        self.cacheFile = cacheFile
        self.offlineDemo = False
        self.cache = self.loadCache()
        self.emptyParks = set()
        # Rebuild the No data badges from saved replies without contacting every park.
        for key, payload in self.cache["queues"].items():
            try:
                if not self.parseRides(payload):
                    self.emptyParks.add(int(key))
            except (ValueError, ConnectionError):
                continue

    # This is when the app saved the reply. Each ride has its own update time.
    def nowIso(self):
        return datetime.datetime.now().replace(microsecond=0).isoformat()

    def loadCache(self):
        # A first run or a damaged file should still let the user try a live search.
        default = {"parks": None, "parksSavedAt": "", "queues": {}, "queueSavedAt": {}}
        if not os.path.isfile(self.cacheFile):
            return default
        try:
            with open(self.cacheFile, "r", encoding="utf-8") as f:
                data = json.load(f)
                if (isinstance(data, dict) and isinstance(data.get("queues", {}), dict)
                        and isinstance(data.get("queueSavedAt", {}), dict)):
                    # Older cache files may have rides but no save times.
                    data.setdefault("parks", None)
                    data.setdefault("parksSavedAt", "")
                    data.setdefault("queues", {})
                    data.setdefault("queueSavedAt", {})
                    return data
        except (OSError, ValueError, RecursionError):
            pass
        return default

    def saveCache(self):
        # Finish writing the new file before replacing the last readable one.
        temp = str(self.cacheFile) + ".tmp"
        try:
            os.makedirs(os.path.dirname(self.cacheFile) or ".", exist_ok=True)
            with open(temp, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, ensure_ascii=False)
            os.replace(temp, self.cacheFile)
        except OSError:
            # The in-memory copy remains usable on a read-only drive.
            return

    def requestJson(self, url, timeout=9):
        # Use the usual connection error path so the demo also tests the cache.
        if self.offlineDemo:
            raise ConnectionError("Offline demo mode is active (simulated outage).")
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "QueuePals/1.0",
                "Accept": "application/json",
            },
        )
        try:
            # Give a slow request a time limit so the refresh button becomes available again.
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw)
        # Keep the reason for the failure so the page can explain what went wrong.
        except urllib.error.HTTPError as err:
            raise ConnectionError(f"API returned HTTP {err.code} ({err.reason}).") from err
        except urllib.error.URLError as err:
            raise ConnectionError(f"Could not reach Queue-Times.com ({err.reason}).") from err
        except TimeoutError as err:
            raise ConnectionError("The request to Queue-Times.com timed out.") from err
        except (ValueError, RecursionError) as err:
            raise ConnectionError("Received unreadable JSON from the API.") from err
        except (OSError, HTTPException) as err:
            raise ConnectionError(f"Request failed: {err}") from err

    # Both requests use the same fallback rules, but their JSON has different shapes.
    def fetchParks(self):
        return self.fetch(PARKS_URL, self.parseParks)

    def fetchParkQueues(self, parkId):
        # JSON object keys are strings, even when the park ID started as a number.
        return self.fetch(PARK_QUEUES_URL.format(parkId=parkId), self.parseRides, str(parkId))

    def fetch(self, url, parse, key=None):
        # The directory has one timestamp. Each park needs its own queue timestamp.
        data = self.cache if key is None else self.cache["queues"]
        times = self.cache if key is None else self.cache["queueSavedAt"]
        try:
            payload = self.requestJson(url)
            # Check the whole reply before letting it replace the last good copy.
            rows = parse(payload)
        except ConnectionError as err:
            with self.cacheLock:
                cached = data.get(key or "parks")
                stamp = times.get(key or "parksSavedAt")
            # An empty list is a valid reply, so only None means we have no saved data.
            if cached is not None:
                try:
                    return parse(cached), True, stamp or "", str(err)
                except ConnectionError:
                    return [], False, "", f"{err} Saved data is also invalid."
            return [], False, "", str(err)

        # Save the reply and its time together so another thread cannot mix them up.
        with self.cacheLock:
            stamp = self.nowIso()
            data[key or "parks"] = payload
            times[key or "parksSavedAt"] = stamp
            if key is not None:
                self.noteRides(int(key), rows)
            self.saveCache()
        return rows, False, stamp, ""

    @staticmethod
    def records(items):
        # Check each record before the rest of the code tries to use its ID or name.
        if not isinstance(items, list):
            raise ConnectionError("Expected a list from Queue-Times.")
        for item in items:
            if (not isinstance(item, dict) or type(item.get("id")) is not int
                    or not isinstance(item.get("name"), str) or not item["name"].strip()):
                raise ConnectionError("Missing or invalid ID or name.")
            yield item

    def parseParks(self, groups):
        parks = []
        # The API groups parks by operator. Keep that name so people can search for it.
        for group in self.records(groups):
            for item in self.records(group.get("parks")):
                if not all(isinstance(item.get(k), str) for k in ("country", "continent", "timezone")):
                    raise ConnectionError("Invalid park location.")
                parks.append(ThemePark(item["id"], item["name"], group["name"],
                                       item["country"], item["continent"], item.get("latitude", "0"),
                                       item.get("longitude", "0"), item["timezone"]))
        if not parks:
            raise ConnectionError("The directory contained no parks.")
        return sorted(parks, key=lambda p: p.name.lower())

    def parseRides(self, payload):
        if not isinstance(payload, dict) or not ("lands" in payload or "rides" in payload):
            raise ConnectionError("Invalid ride directory.")
        # Some parks put rides under lands and others list them directly under the park.
        sections = [(land["name"], land.get("rides")) for land in self.records(payload.get("lands", []))]
        sections.append(("Park Wide", payload.get("rides", [])))
        rides = []
        for land, items in sections:
            for ride in self.records(items):
                wait, opened = ride.get("wait_time"), ride.get("is_open")
                updated = ride.get("last_updated")
                # A closed ride can have no wait. An open ride with no wait could give a false walk-on.
                if opened is False and wait is None:
                    wait = 0
                if (type(opened) is not bool or type(wait) is not int or wait < 0
                        or (updated is not None and not isinstance(updated, str))):
                    raise ConnectionError("Invalid wait or ride status.")
                rides.append(RideItem(ride["id"], ride["name"], land, opened, wait, updated))
        return rides

    def noteRides(self, parkId, rides):
        # A later visit can bring rides back, so a No data badge can disappear.
        if rides:
            self.emptyParks.discard(parkId)
        else:
            self.emptyParks.add(parkId)

    def checkPark(self, parkId):
        # Only a valid reply with zero rides counts as empty. A timeout tells us nothing.
        payload = self.requestJson(PARK_QUEUES_URL.format(parkId=parkId))
        rides = self.parseRides(payload)
        with self.cacheLock:
            self.noteRides(parkId, rides)
        return len(rides)

    def pingApi(self):
        start = datetime.datetime.now()
        groups = self.requestJson(PARKS_URL, timeout=7)
        ms = int((datetime.datetime.now() - start).total_seconds() * 1000)
        # Check the directory too, in case the server replied with unusable data.
        totalParks = len(self.parseParks(groups))
        return ms, len(groups), totalParks
