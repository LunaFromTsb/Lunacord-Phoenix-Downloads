"""Mirror GitHub's Windows installer download counts, never website clicks."""
import datetime
import json
import os
from pathlib import Path
import re
import urllib.request

SOURCE = "LunaFromTsb/Lunacord-Phoenix"
INSTALLER = re.compile(r"^lunacord-phoenix-installer_\d+\.\d+\.\d+_x64-setup\.exe$")


def pages(path):
    page = 1
    while True:
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "Lunacord-download-counter"}
        if os.environ.get("GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
        request = urllib.request.Request(
            f"https://api.github.com/repos/{SOURCE}/{path}?per_page=100&page={page}", headers=headers
        )
        with urllib.request.urlopen(request, timeout=30) as response:
            rows = json.load(response)
        if not isinstance(rows, list):
            raise ValueError("GitHub did not return a list")
        yield from rows
        if len(rows) < 100:
            break
        page += 1


def main():
    assets = []
    for release in pages("releases"):
        if release["draft"] or release["prerelease"]:
            continue
        for asset in pages(f"releases/{release['id']}/assets"):
            if not INSTALLER.fullmatch(asset["name"]):
                continue
            count = asset["download_count"]
            if type(count) is not int or count < 0:
                raise ValueError("Invalid GitHub download count")
            assets.append({"id": asset["id"], "release": release["tag_name"], "name": asset["name"], "downloads": count})
    assets.sort(key=lambda asset: asset["id"])
    result = {
        "schema_version": 1,
        "source_repository": SOURCE,
        "metric": "github_windows_installer_downloads",
        "downloads": sum(asset["downloads"] for asset in assets),
        "completion_verified": False,
        "assets": assets,
    }
    path = Path(__file__).with_name("data.json")
    try:
        previous = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        previous = {}
    if isinstance(previous, dict):
        previous.pop("updated_at", None)
    if previous == result:
        print(f"Unchanged: {result['downloads']} Windows installer downloads")
        return
    result["updated_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    temporary = path.with_suffix(".json.tmp")
    temporary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)
    print(f"Synced {result['downloads']} Windows installer downloads")


if __name__ == "__main__":
    main()
