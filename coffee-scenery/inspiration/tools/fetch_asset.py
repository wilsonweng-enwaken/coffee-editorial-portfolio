#!/usr/bin/env python3
"""Download one release asset from a pinned commit and verify its bytes."""
import argparse
import hashlib
import json
import re
import urllib.request
from pathlib import Path, PurePosixPath
from urllib.parse import quote

def safe_path(value):
    p = PurePosixPath(value)
    if p.is_absolute() or '..' in p.parts or '\\' in value:
        raise ValueError('Use a relative repository path without parent traversal.')
    return p

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--commit', required=True)
    ap.add_argument('--manifest', required=True)
    ap.add_argument('--asset', required=True)
    ap.add_argument('--output', type=Path, required=True)
    a = ap.parse_args()
    if not re.fullmatch(r'[0-9a-f]{40}', a.commit):
        ap.error('--commit must be a full lowercase 40-character commit SHA')
    mpath, asset = safe_path(a.manifest), safe_path(a.asset)
    base = 'https://raw.githubusercontent.com/wilsonweng-enwaken/coffee-editorial-portfolio/' + a.commit + '/'
    with urllib.request.urlopen(base + quote(str(mpath)), timeout=30) as response:
        manifest = json.load(response)
    records = [r for r in manifest['files'] if r['path'] == str(asset)]
    if len(records) != 1:
        ap.error('Asset must appear exactly once in the release manifest')
    record = records[0]
    with urllib.request.urlopen(base + quote(str(mpath.parent / asset)), timeout=90) as response:
        data = response.read()
    if len(data) != record['bytes'] or hashlib.sha256(data).hexdigest() != record['sha256']:
        raise ValueError('Remote bytes do not match the release manifest; nothing was written.')
    a.output.parent.mkdir(parents=True, exist_ok=True)
    with a.output.open('xb') as output:
        output.write(data)
    print('Verified and saved:', a.output)

if __name__ == '__main__':
    main()
