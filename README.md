# Personal Website — Javier Moldón

Static personal webpage hosted at `https://home.iaa.csic.es/~jmoldon/`.

## Structure

- `data/content.json` — All editable website content (bio, research lines, software, selected publications, training events, contact info).
- `data/metrics.json` — Publication & citation counts synced from the curated SciX/ADS library (`DWqT9r27T6eAmXKeKJGEIw`).
- `assets/css/editorial.css` — Standalone stylesheet for the live page (no external CSS frameworks or jQuery).
- `scripts/build.py` — Generates `index.html` from `data/content.json` and `data/metrics.json` (Python standard library only).
- `scripts/update_metrics.py` — Fetches live counts from the SciX/ADS API.
- `.github/workflows/update-metrics.yml` — Monthly GitHub Action that refreshes `data/metrics.json`. The live webpage on the IAA server fetches `data/metrics.json` directly from GitHub so numbers stay current automatically.
- `scripts/deploy.sh` — Rebuilds and `rsync`s only the public website files to the IAA server.

## Editing & Deploying

1. Edit `data/content.json` (or `assets/css/editorial.css`).
2. Rebuild locally:
   ```bash
   python3 scripts/build.py
   ```
3. Preview locally:
   ```bash
   python3 -m http.server 8000
   ```
4. Deploy to the IAA server:
   ```bash
   bash scripts/deploy.sh
   ```

## Enabling Automatic Monthly Publication Updates

1. Copy your free API token from [SciX / ADS API Token settings](https://scixplorer.org/user/settings/token).
2. In GitHub, go to **Settings → Secrets and variables → Actions → New repository secret**:
   - Name: `ADS_API_TOKEN`
   - Value: your token
3. Trigger it once manually under **Actions → Update SciX/ADS Publication Metrics → Run workflow** to verify. After that, it runs automatically on the 1st of every month.

## Cookie-Free Analytics (GoatCounter)

1. Sign up for a free personal account at [goatcounter.com/signup](https://www.goatcounter.com/signup) and choose a site code (e.g. `jmoldon` for `https://jmoldon.goatcounter.com`).
2. Set `"goatcounter_code": "jmoldon"` (using your chosen code) in `data/content.json`.
3. Run `bash scripts/deploy.sh` to rebuild `index.html` and upload it to `home.iaa.csic.es`.

## Restoring the Previous (2022) Version

The original HTML5 UP Stellar version is preserved in git history at commit `02f9ec6`. To inspect or restore it:

```bash
git checkout 02f9ec6 -- index.html assets/
```
