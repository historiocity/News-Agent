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
# This brief identifies itself honestly and does not override the agent.
# On 24 Dec 2026 this script was changed to take an agent argument, after
# testing found that eia.gov and cdc.gov return 403 to 'news-brief/1.0' but
# 200 to 'curl/8.5.0'. That was circumventing an access control: a 403 is the
# operator declining to serve this client, and substituting an identifier the
# server accepts defeats the refusal rather than answering it. Reverted
# 27 Dec 2026. When a host refuses, use another source, ask the operator, or
# report the gap in the issue -- do not change what this client claims to be.
r=$(curl -sS -L -m 35 -A 'news-brief/1.0' -o "$o" -w '%{http_code}\t%{size_download}' "$u" 2>/dev/null)
printf '%s\t%s\t%s\n' "$u" "$r" "$o" >> "$LOG"
printf '%s  %s\n' "$r" "$o"
