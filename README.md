# peakalpha-index-data

Public daily closing values of Indian market indices (Nifty 50, Nifty 100, Nifty 200, Nifty 500, Nifty Midcap 150,
Nifty Smallcap 250, BSE Sensex), one value per trading day, in `index-data.js`.

This repository contains **market index closes only**. It holds no client data, no portfolio data, no credentials and
no secrets.

## Files

- `index-data.js` - the data, as `window.INDEX_DATA = {"<index>": {"YYYY-MM-DD": close, ...}, ...};` plus
  `window.INDEX_DATA_LASTUPDATE = "YYYY-MM-DD";`
- `update_index_data.py` - appends the latest closes from Yahoo Finance (Python standard library only). Historical
  values are never changed, only new dates are appended. Run it locally with `python update_index_data.py`.
- `.github/workflows/update.yml` - GitHub Action that runs the script on weekdays at 13:00 UTC (18:30 IST, after the
  Indian market close) and can be started by hand from the Actions tab. It uses only the built-in `GITHUB_TOKEN`
  (`contents: write`); no secrets are configured. If `index-data.js` changed it commits that one file.

## Using the data

Raw URL: https://raw.githubusercontent.com/peakalphadeepak/peakalpha-index-data/main/index-data.js

If the Action cannot commit, set Settings -> Actions -> General -> Workflow permissions to "Read and write permissions".
