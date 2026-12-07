# Setting up your own copy

This guide takes about 30 minutes, once. After that, a GitHub Action checks HUD, BLS and NYS DOL each month and publishes any new figures. Every copy of the tool loads them on its next page view, wherever it is hosted.

## How it works

```
HUD USER API ─┐
BLS API ──────┼─► GitHub Action (3rd of each month) ─► docs/ny-laymans-ami-data.json on GitHub Pages
NYS DOL file ─┘   runs build/build_data.py                         │
                  checks the data before publishing                ▼
                                                 every copy of the tool, on any site,
                                                 loads this file when a viewer opens it
```

- **The Action** runs `build/build_data.py`. The script pulls HUD's income limits for all 62 counties, BLS wages for each wage area and NYS DOL regional wages. It checks the result and writes two files to the `docs` folder: `ny-laymans-ami-data.json` (the update feed) and `index.html` (the tool, with a saved copy of the data).
- **GitHub Pages** serves the `docs` folder at a public address, for example `https://YOUR-NAME.github.io/NY-Layman-AMI/`.
- **The tool** loads the feed when a viewer opens it. If the feed cannot be reached, it uses its saved copy and says so in the notes.
- **Your keys** are GitHub secrets. Only the Action can read them. They are not in the page or the feed.

## 1. Get the two free keys

**HUD USER token.** Register at [HUD USER](https://www.huduser.gov/portal/dataset/fmr-api.html), sign in, and create a token on the API page. The token is a long string of letters and numbers.

**BLS registration key.** Register at [data.bls.gov/registrationEngine](https://data.bls.gov/registrationEngine/) with an email address and organization name. BLS emails the key from labstat@bls.gov. BLS requires the key to be renewed at least once a year; it emails a reminder.

Keep both somewhere private. Never paste either into the page, the README or a commit.

## 2. Create the repository

1. Sign in at [github.com](https://github.com), or create a free account.
2. Fork this repository, or create a new public repository and upload this folder. GitHub Pages is free for public repositories; the keys stay private either way.

## 3. Add the keys as secrets

In the repository, open **Settings → Secrets and variables → Actions → New repository secret** and add two secrets:

| Name | Value |
| --- | --- |
| `HUD_TOKEN` | your HUD USER token |
| `BLS_API_KEY` | your BLS registration key |

## 4. Turn on GitHub Pages

Open **Settings → Pages**. Under "Build and deployment", choose **Deploy from a branch**, branch `main`, folder `/docs`, and save. The address appears at the top of the page after a minute.

## 5. Run the update once by hand

Open the **Actions** tab, choose **Update data**, and click **Run workflow**. A run takes about two minutes. When it finishes, open your GitHub Pages address. The notes at the bottom of the tool show the HUD year, the BLS period and the date the figures last changed.

## 6. Put the tool on a website

The tool is one self-contained HTML file. Download `docs/index.html` from your GitHub Pages address after the first run. Upload it to any web host, such as Hostinger, as a page or into a folder. It loads the latest figures from your GitHub Pages feed each time it opens, so the hosted copy never needs to be re-uploaded for new data.

To embed it in another page:

```html
<iframe src="https://YOUR-SITE/ny-laymans-ami.html" title="Translate AMIs in NY into layman's terms" style="width:100%;height:2400px;border:0"></iframe>
```

If you publish your own copy, change the email address in the "Suggest an improvement" section of `src/ny-laymans-ami.template.html`. Also change the `og:url` and `og:image` addresses near the top of that file. LinkedIn and other sites use them to show a preview when someone shares a link to the page.

Add `?theme=dark` for the dark version. Add `?county=36047&level=80` to open on a county (five-digit FIPS code) and income level.

## Building on your own computer

You only need this to test changes before committing.

1. Install Python 3.10 or newer. The script uses only Python's standard library.
2. Put your HUD token in `hud_token.txt` and your BLS key in `bls_key.txt` in the project folder. Both are listed in `.gitignore` and are never committed.
3. Optional: put the feed's address in `build/config.json` so local builds know where updates are published:

```json
{ "data_url": "https://YOUR-NAME.github.io/NY-Layman-AMI/ny-laymans-ami-data.json" }
```

4. Run:

```bash
python build/build_data.py
```

To preview, serve the folder (for example `python -m http.server`) and open `docs/index.html`.

## When something goes wrong

A failed run publishes nothing; the last good data stays live, and GitHub emails the repository owner. Open the failed run on the **Actions** tab and read the last lines of the "Pull figures and rebuild" step.

| Message | What to do |
| --- | --- |
| No HUD token | Add the `HUD_TOKEN` secret (step 3). |
| BLS refused the request | Check the `BLS_API_KEY` secret. If the key has expired, renew it at BLS and update the secret. |
| NYS DOL file has changed | NYS DOL changed its file. Compare the columns named in the message with `nysdol_wages()` in the script. |
| counties with no wage area | BLS or HUD changed a county. Update `build/wage_areas.json`. |
| Data failed checks | Read the listed problems. Usually a source published incomplete data; the next monthly run often succeeds. |

## What still needs a person

- **Each spring**, after BLS publishes new OEWS estimates, compare `build/wage_areas.json` with the [BLS county list](https://www.bls.gov/oes/2025/may/ny_counties.htm) for the new year.
- **Once a year**, renew the BLS key.
- **When New York changes its minimum wage**, update `build/minimum_wage.json`. The build prints a reminder each January until the file is updated.
- **Occasionally**, confirm that every code in `build/occupations.json` still exists in OEWS. BLS revises occupation codes about once a decade.
