#!/usr/bin/env bash
set -euo pipefail

# Deploy only the public website files to the IAA server.
# Keeps build scripts, workflows, and source JSON off the web server.

REMOTE="jmoldon@home.iaa.csic.es:~/public_html/"

# Rebuild index.html from data/content.json + data/metrics.json before syncing
python3 scripts/build.py

rsync -avP \
  --relative \
  index.html \
  assets/css/editorial.css \
  data/metrics.json \
  images/jmoldon.jpg \
  images/arp299.jpg \
  images/sn-ia.jpg \
  images/agn-outflow.jpg \
  images/sparks.jpg \
  images/exoplanet.jpg \
  images/skasim-logo.png \
  images/skasim-planner.webp \
  images/skasim-snr.jpg \
  images/bg-masthead.jpg \
  images/icons/radiotelescope_icon.ico \
  "$REMOTE"
