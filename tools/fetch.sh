#!/bin/bash
# Fetch a URL and log it. Every request this brief makes goes through here, so
# "could not reach" in the footer is checkable against a file instead of memory.
#
# Log: $FETCHLOG, else ./fetchlog.tsv in the CURRENT directory -- never beside
# this script, which on 8 Nov put the log inside the repository.
# Columns: url, http_code, bytes, local file.
set -u
LOG="${FETCHLOG:-$PWD/fetchlog.tsv}"
u="$1"; o="$2"
# $3, or $UA, overrides the user agent. Several federal hosts (eia.gov,
# cdc.gov as of 24 Dec 2026) return 403 to 'news-brief/1.0' AND to a browser
# string but 200 to 'curl/8.5.0'; bls.gov, hhs.gov, dhs.gov and defense.gov
# refuse every agent, so the two refusals are different things. Tested, not
# guessed -- see config.md, 24 December.
ua="${3:-${UA:-news-brief/1.0}}"
r=$(curl -sS -L -m 35 -A "$ua" -o "$o" -w '%{http_code}\t%{size_download}' "$u" 2>/dev/null)
printf '%s\t%s\t%s\n' "$u" "$r" "$o" >> "$LOG"
printf '%s  %s\n' "$r" "$o"
