# Translate AMIs in NY into layman's terms

A public web tool that restates HUD income limits (Area Median Income, or AMI) for each New York county as the wages of common jobs. A user selects a county and an income level. The tool returns three example households in plain sentences, followed by a table of median wages for 28 jobs in that county's area.

The tool is designed for government officials and affordable housing developers. They work with AMI terms every day; the residents who read their housing plans usually do not. The sentences are written for use in presentations, fact sheets and public meetings.

Built by Build Upstream Solutions.

## What the tool shows

- **Income levels.** HUD's 30%, 50% and 80% limits for every county. For the five boroughs of New York City, the menu adds 60%, 100% and 120%, calculated with the NYC Department of Housing Preservation and Development (HPD) method.
- **Three example households.** The tool describes one earner living alone, a single parent with one child, and a family of four with two earners. Each sentence names the job, or pair of jobs, whose local median wages come closest to the income limit without going over it. Where no full-time job fits, the tool uses a half-time second earner or a part-time minimum wage example, and a footnote explains the estimate.
- **A wage table.** Median annual wages for 28 jobs across 11 job groups. Where no reliable local wage exists, the table reads "Local data not available. Statewide median wage is $___." and that job is left out of the sentences.
- **Footnotes** on every figure, naming the source, area and period.

## How it stays current

A GitHub Action runs on the 3rd of each month. It pulls the latest figures from HUD, BLS and the New York State Department of Labor (NYS DOL) and checks them. It publishes a small data file to GitHub Pages only when a figure has changed. Every copy of the tool loads that file when a viewer opens it, including copies hosted on other websites. HUD publishes new income limits once a year, usually in April or May; BLS and NYS DOL publish new wages once a year, usually in the spring.

If the data file cannot be reached, the tool uses the copy of the data saved inside it and says so in the notes.

The HUD token and BLS key are GitHub secrets. They are not in the page or the data file.

To set up your own copy, follow [SETUP.md](SETUP.md). It covers the free HUD and BLS keys, GitHub secrets, GitHub Pages and website hosting.

## Data sources and method

[DATA-SOURCES.md](DATA-SOURCES.md) explains each source, how counties are matched to wage areas and how jobs are chosen for the sentences. It also explains, with citations, why the tool treats a wage with a relative standard error above 30% as unreliable.

In brief:

| Figure | Source |
| --- | --- |
| Income limits (30%, 50%, 80%) | HUD, through the HUD USER API |
| NYC 60%, 100%, 120% | Calculated from HUD's 50% limit with the NYC HPD method |
| Wages outside the New York City area | BLS Occupational Employment and Wage Statistics (OEWS), through the BLS Public Data API |
| Wages for the five boroughs, Long Island, Westchester, Putnam and Rockland | NYS DOL regional wages, based on OEWS |
| Statewide wages (used where local data is missing or unreliable) | BLS OEWS, New York State |

## What is in this repository

| Path | What it is |
| --- | --- |
| `src/ny-laymans-ami.template.html` | The tool's source: layout, styles and code, without data. Edit this one. |
| `build/build_data.py` | Pulls the figures, checks them, and writes the feed and the page. Python standard library only. |
| `build/occupations.json` | The 28 jobs, with their federal occupation codes. Edit to add or remove jobs. |
| `build/wage_areas.json` | Which wage area each county uses. Check it each spring. |
| `build/minimum_wage.json` | New York State minimum wage rates. Update when the state changes them. |
| `docs/index.html` | The finished tool. GitHub Pages serves it; this is the file to host. |
| `docs/ny-laymans-ami-data.json` | The update feed every copy of the tool loads. |
| `.github/workflows/update-data.yml` | The monthly GitHub Action. |
| [SETUP.md](SETUP.md) | Setting up your own copy. |
| [DATA-SOURCES.md](DATA-SOURCES.md) | Sources, method and reliability standard. |

The Action rewrites the two files in `docs`, so do not edit them by hand.

## Limits of the method

- A median wage is one worker's pay, not household income. Real households combine wages, part-time work, benefits and other income.
- BLS states most annual wages as the hourly wage × 2,080 hours, a full-time, year-round schedule.
- BLS and NYS DOL publish wages for areas of several counties, not for single counties. Each footnote names the area used.
- Program rules vary. Confirm limits with the agency running a program.

## License

Released under the MIT License (see [LICENSE](LICENSE)). Anyone may copy, change and reuse the code, provided the copyright notice stays with it. The data comes from HUD, BLS and NYS DOL, which publish it for public use.

## AI acknowledgment

This tool was built with help from AI tools. Its figures update automatically from HUD, BLS and the New York State Department of Labor, and no person reviews the figures before they appear here.

Check the figures yourself before you rely on them. Data sources listed above.
