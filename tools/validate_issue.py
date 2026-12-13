#!/usr/bin/env python3
"""Pre-publication validator for a brief issue.

Usage: python3 -I tools/validate_issue.py issues/YYYY-MM-DD.html

Exits non-zero if any BLOCKING check fails. Blocking checks are the ones
that have historically caught real defects before publication; advisory
checks print a warning and do not fail the run.

History of why each check exists is in config.md.
"""
import glob
import os
import re
import sys

BLOCK = []
WARN = []


def block(msg):
    BLOCK.append(msg)


def warn(msg):
    WARN.append(msg)


def main(path, log_path=None):
    s = open(path, encoding="utf-8").read()
    issue_dir = os.path.dirname(path)
    date = os.path.basename(path).replace(".html", "")

    # --- structural integrity -------------------------------------------
    ids = re.findall(r'<(?:article|details|h2)[^>]*\sid="([^"]+)"', s)
    dupes = sorted({i for i in ids if ids.count(i) > 1})
    if dupes:
        block(f"duplicate ids: {dupes}")

    anchors = set(re.findall(r'href="#([^"]+)"', s))
    missing = sorted(a for a in anchors if a not in ids)
    if missing:
        block(f"broken internal anchors: {missing}")

    for href in sorted(set(re.findall(r'href="(20\d\d-\d\d-\d\d\.html)(?:#([^"]*))?"', s))):
        target, frag = href if isinstance(href, tuple) else (href, "")
        tp = os.path.join(issue_dir, target)
        if not os.path.exists(tp):
            block(f"dead cross-issue link: {target}")
        elif frag:
            tids = re.findall(r'<(?:article|details|h2)[^>]*\sid="([^"]+)"', open(tp, encoding="utf-8").read())
            if frag not in tids:
                # Name the issue that does carry the id. Cross-links written
                # from memory of which day a story ran have been wrong on
                # three consecutive days; a block that says where to point
                # turns that into a one-step fix.
                elsewhere = sorted(
                    os.path.basename(f)
                    for f in glob.glob(os.path.join(os.path.dirname(path) or ".", "2026-*.html"))
                    if "grok" not in f and f'id="{frag}"' in open(f, encoding="utf-8", errors="replace").read()
                )
                hint = f" -- that id is in: {', '.join(elsewhere)}" if elsewhere else " -- that id is in no issue"
                block(f"dead cross-issue anchor: {target}#{frag}{hint}")

    for tag in ("div", "article", "details", "figure", "section"):
        o = len(re.findall(rf"<{tag}[\s>]", s))
        c = len(re.findall(rf"</{tag}>", s))
        if o != c:
            block(f"tag mismatch <{tag}>: {o} open, {c} close")

    title = re.search(r"<title>(.*?)</title>", s)
    if not title:
        block("no <title>")
    elif date.replace("-", "") not in re.sub(r"\D", "", title.group(1)).replace("", ""):
        d = date.split("-")
        # The filename is not always a date (ad-hoc checks, test copies); the
        # date check should not crash the whole validator when it isn't.
        if len(d) == 3 and d[2].lstrip("0") not in title.group(1):
            warn(f"title may carry the wrong date: {title.group(1)}")

    # --- divergence (added 4 Nov 2026 after nine issues carried none) ----
    div_boxes = len(re.findall(r'<div class="div">', s))
    leads = len(re.findall(r"<article id=", s))
    print(f"leads: {leads}   divergence boxes: {div_boxes}")
    if leads and div_boxes == 0:
        block(
            "NO DIVERGENCE BOXES. SKILL.md §6 requires one wherever sources genuinely "
            "disagree. Zero is permitted only if every lead is genuinely uncontested — "
            "which has been true on none of the days it was claimed."
        )

    # Buried divergence: phrases that signal a disagreement compressed into a clause.
    tells = [
        "can be read two ways", "read two ways", "two readings", "cuts both ways",
        "the question is whether", "either way", "it is equally consistent",
        "on the other hand", "a different reading",
    ]
    # Scoped to editorial prose. The footer is provenance and may name the rule
    # it is enforcing; the check exists to catch a disagreement disposed of in a
    # clause inside a story, not to stop the brief describing its own standard.
    prose = " ".join(
        re.findall(r"<article id=.*?</article>", s, re.S)
        + re.findall(r'<details class="short".*?</details>', s, re.S)
    )
    text = re.sub(r"<[^>]+>", " ", prose).lower()
    found = sorted({t for t in tells if t in text})
    if found:
        # Only a problem if the phrase sits outside a divergence box.
        outside = []
        boxes = " ".join(re.findall(r'<div class="div">(.*?)</div>', prose, re.S)).lower()
        boxes = re.sub(r"<[^>]+>", " ", boxes)
        for t in found:
            if text.count(t) > boxes.count(t):
                outside.append(t)
        if outside:
            block(f"buried divergence — these phrases appear outside any divergence box: {outside}")

    # --- gather (SKILL.md §2) --------------------------------------------
    # The survey decayed silently over six weeks: distinct source domains fell
    # 10 -> 4 while every mechanical check stayed green, because nothing counted
    # them. These count them.
    domains = sorted({
        re.sub(r"^www\.", "", m.group(1)).lower()
        for m in re.finditer(r'href="https?://([^/"]+)', s)
        if "historiocity" not in m.group(1) and "github" not in m.group(1)
    })
    print(f"source domains: {len(domains)}  {' '.join(domains)}")
    if len(domains) < 8:
        block(
            f"only {len(domains)} distinct source domains. §2 requires 14–18 sources "
            "with at least half outside the watchlist; under 8 domains means the "
            "survey did not happen and the topic list is one outlet's front page."
        )

    # The provenance line must state the balance, and the balance must hold.
    pm = re.search(
        r"(\d+)\s+sources checked,?\s*(?:and\s+)?(\d+)\s+of them outside the watchlist",
        re.sub(r"<[^>]+>", " ", s), re.I,
    )
    if not pm:
        block(
            "provenance line does not state 'N sources checked, M of them outside "
            "the watchlist' — §2 requires the balance be auditable, not asserted."
        )
    else:
        tot, out = int(pm.group(1)), int(pm.group(2))
        print(f"provenance: {tot} sources, {out} outside the watchlist")
        if not (14 <= tot <= 18) and tot < 14:
            block(f"provenance claims {tot} sources checked; §2 requires 14–18")
        if out * 2 < tot:
            block(
                f"provenance claims {out} of {tot} sources outside the watchlist; "
                "§2 requires at least half. This is the load-bearing rule in §2."
            )

    # --- fetch log cross-check (SKILL.md §2, "record what you checked") -----
    # On 6 November two front pages were downloaded, never parsed, and then
    # reported in print as unreachable. Counting cited domains cannot catch
    # that -- only comparing the footer against what the run actually fetched
    # can. Pass the run's fetchlog.tsv as the second argument.
    if log_path:
        try:
            rows = [l.rstrip("\n").split("\t") for l in open(log_path) if l.strip()]
        except OSError as e:
            block(f"fetch log {log_path} could not be read: {e}")
            rows = []
        fetched_ok, fetched_bad = {}, {}
        for r in rows:
            if len(r) < 4:
                continue
            url, code = r[0], r[1]
            host = re.sub(r"^www\.", "", url.split("/")[2]).lower()
            (fetched_ok if code == "200" else fetched_bad).setdefault(host, []).append(code)
        cited = {
            re.sub(r"^www\.", "", m.group(1)).lower()
            for m in re.finditer(r'href="https?://([^/"]+)', s)
        }
        text_l = re.sub(r"<[^>]+>", " ", s).lower()
        print(f"fetch log: {len(rows)} requests, {len(fetched_ok)} hosts returned 200")

        # (a) A host fetched successfully must be cited, or named in the prose
        #     as fetched-and-unread. Silence about it is the failure mode.
        silent = [
            h for h in sorted(fetched_ok)
            if h not in cited and h.split(".")[-2:] != []
            and not any(h in c or c in h for c in cited)
            and h.split(".")[0] not in text_l and h.split(".")[-2] not in text_l
        ]
        if silent:
            block(
                "fetched and never mentioned: " + ", ".join(silent) +
                " -- each returned 200. Cite it, or say in the issue that it was "
                "fetched and not read. Dropping it silently is what happened on 6 November."
            )

        # (b) Do not call a host unreachable when the log says it answered.
        for h in sorted(fetched_ok):
            if fetched_bad.get(h):
                continue
            for phrase in ("could not reach", "unreadable", "defeated"):
                for m in re.finditer(re.escape(phrase), text_l):
                    seg = text_l[max(0, m.start() - 400):m.start() + 400]
                    if h in seg or h.split(".")[0] in seg:
                        warn(
                            f"'{h}' returned 200 in the fetch log but appears near "
                            f"'{phrase}' in the issue -- check the claim is about a "
                            "specific page, not the source."
                        )
                        break

    # --- house format ----------------------------------------------------
    shorts = re.findall(r'<details class="short" id="([^"]+)">(.*?)</details>', s, re.S)
    print(f"shorts: {len(shorts)}")
    if not shorts:
        block('no <details class="short"> items — wrong markup for the "Also today" tier')
    elif len(shorts) < 6:
        block(
            f"only {len(shorts)} short items. §5 expects typically 8–15. A thin "
            "'Also today' tier is the first visible symptom of a skipped survey."
        )

    nav = len(re.findall(r'<nav[^>]*>.*?</nav>', s, re.S)) and len(
        re.findall(r'<li><a href="#', re.search(r"<nav[^>]*>(.*?)</nav>", s, re.S).group(1))
    )
    # The jump list carries every lead, then "Also today", then the local
    # section when it renders. SKILL.md §5 makes the local section conditional,
    # so the expected count is conditional too -- this check blocked a correct
    # issue on 16 November, the first day the Florida section ran since the
    # check was written.
    local = bool(re.search(r'<h2 class="section" id="(florida|local)[^"]*"', s))
    want = leads + 1 + (1 if local else 0)
    if nav and nav != want:
        block(f"nav has {nav} links for {leads} leads (expected {want}: "
              f"one per lead, Also today"
              + (", and the local section)" if local else ")"))

    if "**" in re.sub(r"<[^>]+>", "", s):
        block("stray markdown asterisks in rendered text")
    if "<b></b>" in s:
        block("empty <b></b>")

    raw_amp = [
        m.start() for m in re.finditer(r"&(?!amp;|lt;|gt;|quot;|#\d+;|[a-zA-Z]+;)", s)
    ]
    script = {(m.start(), m.end()) for m in re.finditer(r"<script.*?</script>", s, re.S)}
    bad_amp = [i for i in raw_amp if not any(a <= i <= b for a, b in script)]
    if bad_amp:
        block(f"{len(bad_amp)} unescaped ampersand(s) outside <script>")

    # --- length advisories ------------------------------------------------
    for m in re.finditer(r'<article id="([^"]+)">(.*?)</article>', s, re.S):
        body = re.sub(r'<p class="sources">.*', "", m.group(2), flags=re.S)

        # Three units inside a lead are not narrative and are counted apart.
        # Each one used to inflate the narrative figure until it stopped meaning
        # anything:
        #   the divergence box    -- a lead whose substance sits in the box
        #                            reads as thin when it is not;
        #   the correction box    -- the stripper here matched <p class="corr">,
        #                            which the house markup has never emitted;
        #                            it is <div class="corr"> (15 Nov);
        #   the "Dig deeper"      -- SKILL.md §6 asks for ~250 visible plus a
        #   <details> expansion      ~500-word expansion, so counting them
        #                            together guarantees the warning fires on a
        #                            lead built exactly to spec (15 Nov).
        def _take(pattern):
            nonlocal body
            chunks = re.findall(pattern, body, re.S)
            body = re.sub(pattern, "", body, flags=re.S)
            return len(re.sub(r"<[^>]+>", " ", " ".join(chunks)).split())

        boxw = _take(r'<div class="div">(.*?)</div>')
        # A figcaption is provenance for a figure -- the series, the scale note,
        # what is marked -- in the same way <p class="sources"> is provenance
        # for the story, and that is already stripped above. Counting it as
        # narrative made a 320-word lead with a chart read as 450.
        capw = _take(r"<figcaption>(.*?)</figcaption>")
        corrw = _take(r'<div class="corr">(.*?)</div>')
        expw = _take(r"<details>(.*?)</details>")
        n = len(re.sub(r"<[^>]+>", " ", body).split())
        parts = [(boxw, "the divergence box"), (corrw, "the correction box"),
                 (expw, "the expansion"), (capw, "the figure caption")]
        extra = "".join(f" + {w} in {label}" for w, label in parts if w)
        if n and not (240 <= n <= 430):
            warn(f"lead '{m.group(1)}' is {n} narrative words{extra} (target ~250–400)")
        if expw and not (300 <= expw <= 650):
            warn(f"lead '{m.group(1)}' expansion is {expw} words (target ~500)")

    for sid, body in shorts:
        # Strip the provenance line before counting, exactly as the lead loop
        # above does. It was not stripped here, so every short written to spec
        # with a full citation and its caveats measured ~60-90 words over and
        # warned (13 Dec); the same defect as the <div class="corr"> one logged
        # on 15 Nov. The target is narrative words, in both tiers.
        body = re.sub(r'<p class="sources">.*', "", body, flags=re.S)
        n = len(re.sub(r"<[^>]+>", " ", body).split())
        if not (130 <= n <= 280):
            warn(f"short '{sid}' is {n} words (target ~150–250)")

    # --- report -----------------------------------------------------------
    for w in WARN:
        print(f"  warn:  {w}")
    for b in BLOCK:
        print(f"  BLOCK: {b}")
    if BLOCK:
        print(f"\nFAILED — {len(BLOCK)} blocking issue(s). Do not publish.")
        return 1
    print("\nPASSED" + (f" with {len(WARN)} advisory warning(s)." if WARN else "."))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
