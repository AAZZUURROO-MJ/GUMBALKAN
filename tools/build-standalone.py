#!/usr/bin/env python3
"""Složí přehrávač a jeden závod do jediného souboru HTML, který jde poslat e-mailem a otevřít bez serveru.

Použití:  python3 tools/build-standalone.py races/<zavod>.json tracks/<okruh>.json vystup-v1.0.html
"""
import sys
race, track, out = sys.argv[1:4]
read = lambda p: open(p, encoding="utf-8").read()
html = read("index.html")
embed = lambda p: read(p).replace("</", "<\\/")
html = html.replace("/*RACE*/", embed(race)).replace("/*TRACK*/", embed(track))
open(out, "w", encoding="utf-8").write(html)
print(out, len(html), "bytes")
