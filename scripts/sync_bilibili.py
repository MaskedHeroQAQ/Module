"""Resolve QingRex script references before replacing the published module."""

from functools import cache
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit


SPARKLE = b"https://raw.githubusercontent.com/kokoryh/Sparkle/"
PIN = b"b067ab3e802baf3121d50eb594944ec9a3bacddb"
FALLBACKS = {
    SPARKLE + b"refs/heads/master/dist/" + name: SPARKLE + PIN + b"/dist/" + name
    for name in (b"bilibili.airborne.js", b"bilibili.protobuf.js")
}
SCRIPT_PATH = re.compile(rb",[ \t]*script-path[ \t]*=[ \t]*([^,\s]+)")


def downloadable(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None:
        raise ValueError("Expected a public HTTPS script URL without credentials")
    result = subprocess.run([
        "curl", "--silent", "--show-error", "--location", "--globoff",
        "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "5",
        "--max-time", "20", "--retry", "2", "--retry-max-time", "45",
        "--output", "/dev/null", "--write-out", "%{http_code} %{size_download} %{content_type}",
        "--", url,
    ], check=True, capture_output=True, text=True)
    code, size, content_type = result.stdout.split(" ", 2)
    if code == "404":
        return False
    if code != "200" or int(size) == 0 or content_type.lower().split(";", 1)[0] in {"text/html", "application/xhtml+xml"}:
        raise ValueError(f"Script download returned HTTP {code} without a usable script: {url}")
    return True


def resolve_scripts(module, probe):
    reachable = cache(probe)
    lines = module.splitlines(keepends=True)
    in_scripts = found = False
    for index, line in enumerate(lines):
        row = line.strip()
        if row.startswith(b"[") and row.endswith(b"]"):
            in_scripts = row == b"[Script]"
        elif in_scripts and row and not row.startswith((b"#", b";", b"//")):
            matches = list(SCRIPT_PATH.finditer(line))
            if len(matches) != 1:
                raise ValueError("Expected one script-path per [Script] entry")
            start, end = matches[0].span(1)
            url = line[start:end]
            if not reachable(url.decode("ascii")):
                fallback = FALLBACKS.get(url)
                if fallback is None or not reachable(fallback.decode("ascii")):
                    raise ValueError(f"Script returned HTTP 404: {(fallback or url).decode('ascii')}")
                lines[index] = line[:start] + fallback + line[end:]
            found = True
    if not found:
        raise ValueError("No script dependencies found")
    return b"".join(lines)


if __name__ == "__main__":
    candidate = Path(sys.argv[1])
    try:
        validated = resolve_scripts(candidate.read_bytes(), downloadable)
    except (ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Bilibili validation failed; keeping the published module: {error}") from error
    candidate.write_bytes(validated)
