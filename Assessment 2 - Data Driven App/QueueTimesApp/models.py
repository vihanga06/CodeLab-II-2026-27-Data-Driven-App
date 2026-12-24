import datetime
from functools import lru_cache
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


# Several parks share a time zone. Reuse it when the clock ticks.
@lru_cache(maxsize=64)
def parkZone(name):
    # Try the computer's time zones first, then the bundled files on Windows.
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        try:
            with ZipFile(Path(__file__).parent / "assets" / "park_zones.zip") as archive:
                with archive.open(name) as stream:
                    return ZoneInfo.from_file(stream, key=name)
        except (KeyError, ValueError, OSError, BadZipFile):
            return None



# The first address lists parks. The second needs the ID of the chosen park.
PARKS_URL = "https://queue-times.com/parks.json"
PARK_QUEUES_URL = "https://queue-times.com/parks/{parkId}/queue_times.json"
ATTRIBUTION_URL = "https://queue-times.com/"


# Keep the location, operator and map details together for each park.
class ThemePark:
    def __init__(self, parkId, name, groupName, country, continent, latitude, longitude, timezone):
        self.parkId = int(parkId)
        self.name = name
        self.groupName = groupName
        self.country = country
        self.continent = continent
        self.latitude = str(latitude)
        self.longitude = str(longitude)
        self.timezone = timezone

    def localTime(self):
        zone = parkZone(self.timezone)
        # Showing the computer's time here could put a visitor in the wrong time zone.
        if zone is None:
            return "Local time unavailable"
        return datetime.datetime.now(zone).strftime("Park time %a %H:%M")

    def matchesFilter(self, query="", continent="All"):
        if continent != "All" and self.continent != continent:
            return False
        if query:
            # Search all the fields at once so a country works just as well as a park name.
            q = query.lower().strip()
            haystack = f"{self.name} {self.country} {self.groupName} {self.continent}".lower()
            if q not in haystack:
                return False
        return True

    def mapUrl(self):
        # The marker and the centre of the map use the same coordinates.
        return (
            f"https://www.openstreetmap.org/?mlat={self.latitude}&mlon={self.longitude}"
            f"#map=15/{self.latitude}/{self.longitude}"
        )


# A ride carries the values from one API update, including its open or closed status.
class RideItem:
    def __init__(self, rideId, name, landName, isOpen, waitTime, lastUpdated):
        self.rideId = int(rideId)
        self.name = name
        self.landName = landName
        self.isOpen = bool(isOpen)
        self.waitTime = int(waitTime or 0)
        self.lastUpdated = lastUpdated or ""

    def waitTier(self):
        # Check the status first because a closed ride can also have a zero-minute wait.
        if not self.isOpen:
            return "closed"
        if self.waitTime <= 10:
            return "short"
        if self.waitTime <= 35:
            return "open"
        if self.waitTime <= 55:
            return "busy"
        return "peak"

    def waitText(self):
        if not self.isOpen:
            return "Closed"
        # Call an open ride with no queue a walk-on so it is easy to spot.
        if self.waitTime == 0:
            return "Walk-on (0m)"
        if self.waitTime == 1:
            return "1 min"
        return f"{self.waitTime} mins"

    def updatedText(self):
        if not self.lastUpdated:
            return "Unknown"
        try:
            # The Z at the end of the API time means UTC.
            clean = self.lastUpdated.replace("Z", "+00:00")
            stamp = datetime.datetime.fromisoformat(clean)
            now = datetime.datetime.now(datetime.timezone.utc)
            # A small difference between clocks should never show a negative age.
            mins = max(0, int((now - stamp).total_seconds() // 60))
            if mins < 1:
                return "Just now"
            if mins < 60:
                return f"{mins}m ago"
            hrs = mins // 60
            if hrs < 24:
                return f"{hrs}h ago"
            # For older replies the date is more useful than a large number of hours.
            return stamp.astimezone(datetime.timezone.utc).strftime("%d %b %H:%M UTC")
        except (TypeError, ValueError, OverflowError):
            return self.lastUpdated[:16].replace("T", " ")


def formatDuration(mins):
    mins = max(0, int(mins))
    if mins < 60:
        return f"{mins} min" if mins == 1 else f"{mins} mins"
    # Split the minutes into whole hours and the minutes left over.
    hrs, rem = divmod(mins, 60)
    if rem == 0:
        return f"{hrs} hr" if hrs == 1 else f"{hrs} hrs"
    return f"{hrs}h {rem}m"


def formatSavedStamp(isoStamp):
    # Old cache files can be missing the time. Never guess when they were saved.
    if not isoStamp:
        return "unknown time"
    try:
        dt = datetime.datetime.fromisoformat(isoStamp)
        return dt.strftime("%d %b %Y %H:%M")
    except (TypeError, ValueError, OverflowError):
        return "unknown time"
