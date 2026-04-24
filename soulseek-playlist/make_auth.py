#!/usr/bin/env python3
"""
Converts the Chrome DevTools 'copy headers' format to browser.json for ytmusicapi.
The Chrome format has name and value on alternating lines with blank lines between.
"""
from ytmusicapi.auth.browser import setup_browser

with open("headers.txt", "r", encoding="utf-8") as f:
    raw = f.read()

# Chrome DevTools copies headers with name and value on separate lines,
# separated by blank lines. Convert to "name: value\n" format.
lines = [l.rstrip() for l in raw.splitlines()]

# Remove blank lines and pair up name/value
non_empty = [l for l in lines if l.strip()]

converted = []
i = 0
while i < len(non_empty) - 1:
    name = non_empty[i].strip()
    value = non_empty[i + 1].strip()
    # Skip pseudo-headers like :authority, :method etc
    if not name.startswith(":"):
        converted.append(f"{name}: {value}")
    i += 2

headers_str = "\n".join(converted)
print("Converted headers preview (first 5):")
for line in converted[:5]:
    print(" ", line[:80])

setup_browser("browser.json", headers_str)
print("\nbrowser.json created successfully!")
