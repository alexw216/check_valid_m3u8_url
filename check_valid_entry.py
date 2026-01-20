import asyncio
import aiohttp
from urllib.parse import urljoin

INPUT = "n"
OUTPUT = "valid_entries.txt"

SEGMENT_TIMEOUT = 8
PLAYLIST_TIMEOUT = 30


async def fetch_text(session, url):
    try:
        async with session.get(url, timeout=10) as resp:
            if resp.status == 200:
                return await resp.text()
            return None
    except Exception:
        return None


async def head_request(session, url):
    try:
        async with session.head(url, timeout=SEGMENT_TIMEOUT) as resp:
            return resp.status
    except Exception:
        return None


async def validate_playlist(session, m3u8_url):
    print(f"Checking m3u8: {m3u8_url}")

    playlist = await fetch_text(session, m3u8_url)
    if not playlist:
        print("  ❌ Cannot fetch playlist")
        return False

    # Extract only the FIRST .ts segment
    first_ts = None
    for line in playlist.splitlines():
        line = line.strip()
        if line.endswith(".ts"):
            first_ts = line
            break

    if not first_ts:
        print("  ❌ No .ts segments found")
        return False

    # Resolve relative URL
    ts_url = first_ts if first_ts.startswith("http") else urljoin(m3u8_url, first_ts)

    print(f"    → Checking first segment: {ts_url}")

    try:
        status = await asyncio.wait_for(head_request(session, ts_url), timeout=SEGMENT_TIMEOUT)
    except asyncio.TimeoutError:
        print(f"  ❌ Timeout on first segment")
        return False

    if not status or status < 200 or status >= 300:
        print(f"  ❌ Broken first segment: {ts_url} (HTTP {status})")
        return False

    print("  ✅ Playlist OK (first segment good)")
    return True


async def main():
    async with aiohttp.ClientSession() as session:
        with open(INPUT, "r") as f:
            lines = [line.strip() for line in f if line.strip()]

        valid_lines = []

        for line in lines:
            parts = [p.strip() for p in line.split(",")]
            if len(parts) < 4:
                print(f"Skipping malformed line: {line}")
                continue

            m3u8_url = parts[3]

            try:
                ok = await asyncio.wait_for(validate_playlist(session, m3u8_url), timeout=PLAYLIST_TIMEOUT)
            except asyncio.TimeoutError:
                print(f"  ❌ Playlist timed out: {m3u8_url}")
                ok = False

            if ok:
                valid_lines.append(line)

        with open(OUTPUT, "w") as f:
            for line in valid_lines:
                f.write(line + "\n")

        print(f"\nDone. Valid entries saved to {OUTPUT}")


if __name__ == "__main__":
    asyncio.run(main())

