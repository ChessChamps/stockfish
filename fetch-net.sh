#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
set -eu
CDPATH='' cd "$(dirname "$0")"

net=nn-1a298aa575a0.nnue
file="Upstream/$net"
expected=$(awk -v path="$file" '$2 == path { print $1 }' SHA256SUMS)
if [ "${#expected}" -ne 64 ]; then
    echo "Missing or invalid SHA-256 for $file" >&2
    exit 1
fi

if command -v sha256sum >/dev/null 2>&1; then
    check() { sha256sum -c -; }
elif command -v shasum >/dev/null 2>&1; then
    check() { shasum -a 256 -c -; }
else
    echo "Install sha256sum or shasum to verify the network." >&2
    exit 1
fi

verify() {
    printf '%s  %s\n' "$expected" "$1" | check >/dev/null
}

if [ -f "$file" ] && verify "$file"; then
    echo "Already verified $file ($expected)"
    exit 0
fi

# Keep the existing file intact until a complete replacement passes verification.
tmp=$(mktemp "$file.tmp.XXXXXX")
trap 'rm -f "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
for url in "https://tests.stockfishchess.org/api/nn/$net" \
           "https://raw.githubusercontent.com/official-stockfish/networks/master/$net"; do
    echo "Fetching $url"
    if curl -q --fail --silent --show-error --location --proto '=https' \
        --connect-timeout 15 --max-time 300 --output "$tmp" "$url"; then
        if verify "$tmp"; then
            mv -f "$tmp" "$file"
            echo "Verified $file ($expected)"
            exit 0
        fi
        echo "SHA-256 mismatch for $url" >&2
    fi
done
echo "Could not download a verified copy of $net." >&2
exit 1
