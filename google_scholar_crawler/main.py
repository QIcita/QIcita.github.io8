import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup


def profile_id():
    config = (Path(__file__).resolve().parent.parent / "_config.yml").read_text()
    profile = re.search(r"""^\s*googlescholar\s*:\s*["']([^"']+)["']""", config, re.MULTILINE)
    if profile:
        return parse_qs(urlparse(profile.group(1)).query)["user"][0]
    raise ValueError("Missing Google Scholar profile in _config.yml")


def citation_count(html):
    # The first numeric cell is the all-time total, not the recent-years count.
    page = BeautifulSoup(html, "html.parser")
    cell = page.select_one("#gsc_rsb_st tr:first-child td.gsc_rsb_std")
    value = cell.get_text(strip=True) if cell else ""
    if not re.fullmatch(r"[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+", value):
        raise ValueError("No valid citation total in the public Scholar profile")
    return int(value.replace(",", ""))


def fetch_profile(scholar_id):
    url = "https://scholar.google.com.hk/citations?" + urlencode({"user": scholar_id, "hl": "zh-CN"})
    request = Request(url, headers={"User-Agent": "QIcita-Homepage/1.0 (+https://qicita.github.io/QIcita.github.io6/)"})
    with urlopen(request, timeout=30) as response:
        if parse_qs(urlparse(response.url).query).get("user") != [scholar_id]:
            raise ValueError("Scholar redirected away from the configured profile")
        count = citation_count(response.read())

    return {
        "scholar_id": scholar_id,
        "citedby": count,
        "updated": datetime.now(timezone.utc).isoformat(),
        "source": url,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--previous", type=Path, help="Last published statistics, if any")
    args = parser.parse_args()
    scholar_id = profile_id()
    try:
        data = fetch_profile(scholar_id)
    except (OSError, ValueError) as error:
        # Bootstrap only: never replace a previous successful fetch with the bundled snapshot.
        if args.previous is None or args.previous.exists():
            print(f"::error::Scholar refresh failed: {error}. Previous data retained.")
            raise
        snapshot = Path(__file__).resolve().parent.parent / "_data" / "google_scholar.json"
        data = json.loads(snapshot.read_text())
        if data["scholar_id"] != scholar_id:
            raise
        print(f"::warning::Scholar refresh failed: {error}. Initializing from {data['updated']} snapshot.")

    count = data["citedby"]
    shield = {"schemaVersion": 1, "label": "citations", "message": str(count)}
    output = Path("results")
    output.mkdir(exist_ok=True)
    (output / "gs_data.json").write_text(json.dumps(data) + "\n")
    (output / "gs_data_shieldsio.json").write_text(json.dumps(shield) + "\n")
    print(f"Google Scholar: {count} citations at {data['updated']}")


if __name__ == "__main__":
    main()
