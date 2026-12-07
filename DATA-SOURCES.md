# Data sources and method

This page describes where each figure comes from, how the build script combines them, and the standards the tool applies before showing a wage.

## Income limits: HUD

HUD publishes income limits through the [HUD USER API](https://www.huduser.gov/portal/dataset/fmr-api.html). The script reads the county list (`fmr/listCounties/NY`), the income limits for each county (`il/data/{fips_code}`) and the Fair Market Rent (FMR) areas (`fmr/statedata/NY`). It sends a free HUD USER token with each request and waits 1.1 seconds between requests to stay within HUD's limit of about 60 requests a minute.

**Combined areas.** Each county uses the limits of its HUD FMR area. HUD's New York, NY HUD Metro FMR Area has eight counties: Bronx, Kings, New York, Queens, Richmond, Putnam, Rockland and Westchester. HUD calculates that area's limits over all eight counties, and the tool uses those limits for each of them. Federal law (42 U.S.C. § 1437a(b)(2)(D)) also has HUD publish limits for Westchester and Rockland as if each county stood alone. Some programs located in those counties use the county limits, so the tool's footnote says so.

**NYC HPD levels.** For the five boroughs, the tool adds 60%, 100% and 120% of AMI. These are calculated as HUD's 50% limit × the percentage ÷ 50, the method NYC HPD uses for its published table ([HPD, Area Median Income](https://www.nyc.gov/site/hpd/services-and-information/area-median-income.page)). HUD does not publish these levels.

## Wages: BLS

The U.S. Bureau of Labor Statistics (BLS) publishes wages by occupation in its Occupational Employment and Wage Statistics (OEWS) survey. The script reads them through the [BLS Public Data API](https://www.bls.gov/developers/) (version 2, which requires a free registration key). OEWS series hold only the most recent year; the current release is for May 2025.

Each OEWS series ID has 25 characters. It joins `OEU`, an area type (`M` for metropolitan and nonmetropolitan areas, `S` for states) and a seven-digit area code. Then come a six-digit industry code (`000000` for all industries), the six-digit occupation code and a two-digit data type. The script reads two data types for each job and area:

| Data type | Meaning |
| --- | --- |
| `13` | Annual median wage |
| `05` | Relative standard error of the mean wage, in percent |

One build reads about 900 series in 18 requests. The free key allows 500 requests a day.

**Geography.** BLS publishes occupational wages for metropolitan areas and for nonmetropolitan areas made of rural counties. It does not publish them for single counties. BLS lists the area each county belongs to at [OEWS county list for New York](https://www.bls.gov/oes/2025/may/ny_counties.htm). The tool uses the smallest area with published data and names it in a footnote. `build/wage_areas.json` holds the county list; BLS sometimes moves counties between areas, so check the list each spring.

**Annual wages.** BLS states most annual wages as the hourly wage × 2,080 hours, a full-time, year-round schedule ([OEWS technical notes](https://www.bls.gov/oes/2025/may/oes_tec.htm)). A median wage is one worker's pay, not household income.

**Terms of use.** BLS asks users to note: "BLS.gov cannot vouch for the data or analyses derived from these data after the data have been retrieved from BLS.gov." ([BLS terms of service](https://www.bls.gov/developers/termsOfService.htm)). The tool shows this statement in its wage footnote.

## Wages: NYS Department of Labor regions

BLS places ten New York counties in one area with northern New Jersey: the five boroughs, Nassau, Suffolk, Westchester, Putnam and Rockland. For those counties, the tool uses the smaller Labor Market Regions of the New York State Department of Labor (NYS DOL):

| NYS DOL region | Counties in the BLS New York City area |
| --- | --- |
| New York City | Bronx, Kings, New York, Queens, Richmond |
| Long Island | Nassau, Suffolk |
| Hudson Valley | Westchester, Putnam, Rockland |

NYS DOL publishes these figures in one downloadable file ([NYS DOL, Occupational Wages](https://dol.ny.gov/occupational-wages-0); file: `https://dol.ny.gov/statistics-oewswagezip`). No key is needed. NYS DOL bases the figures on the BLS OEWS survey and adjusts them forward for wage growth using the BLS Employment Cost Index. NYS DOL states that they are not official BLS data and that BLS has not validated them ([NYS DOL technical notes](https://dol.ny.gov/occupational-employment-and-wage-statistics-technical-notes)). Every NYS DOL figure in the tool carries a footnote that says so.

If the NYS DOL file cannot be downloaded or its columns change, the build stops and the last good data stays live.

## Reliability standard: 30% relative standard error

**What the measure is.** A relative standard error (RSE) is the standard error of an estimate divided by the estimate. An RSE of 10% means the sampling error is one-tenth of the estimate. Higher values mean the survey sample supports the figure less well.

**The rule.** The tool treats a BLS area wage as unreliable when the RSE of the job's mean wage is above 30%. An unreliable or unpublished wage is shown in the table as "Local data not available. Statewide median wage is $___." and the job is left out of the example sentences. BLS publishes an RSE for mean wages only, not medians, so the mean-wage RSE serves as the check for the median.

**Why 30%.** A 30% limit is the most common reliability threshold among federal statistical agencies:

- BLS footnotes estimates with an RSE above 30% in its Modeled Wage Estimates, a related BLS wage product ([BLS, Modeled Wage Estimates: relative standard errors](https://www.bls.gov/mwe/mwe-rse.htm)).
- The National Center for Health Statistics (NCHS) considers an estimate reliable when its RSE is 30% or less ([NCHS, Statistical reliability](https://www.cdc.gov/nchs/hus/sources-definitions/statistical-reliability.htm)). Many state health surveys follow the NCHS rule.
- The U.S. Census Bureau's quality standard for the American Community Survey requires the coefficient of variation (the same measure) of most key estimates to be below 30% ([Census Bureau, ACS quality standards](https://www.census.gov/programs-surveys/acs/methodology/sample-size-and-data-quality/quality-standards-metrics-definitions.html)).

Stricter limits exist. The California Health Interview Survey uses 20% in some cases ([California Health and Human Services, survey and suppression rules](https://kb.data.chhs.ca.gov/ddg/appendix/20.-appendix-h-survey-and-suppression-rules)). A 20% limit would move more jobs to the statewide figure. The 12% and 40% bands that appear in some guides come from the mapping software company Esri, not from the Census Bureau, so the tool does not rely on them.

BLS also withholds OEWS estimates that fail its own quality review before publication ([OEWS Handbook of Methods, presentation](https://www.bls.gov/opub/hom/oews/presentation.htm)). The 30% rule applies on top of that review.

**NYS DOL figures.** NYS DOL does not publish error measures for its regional wages, so the 30% rule cannot be applied to them. The tool uses each published NYS DOL median and falls back to the statewide BLS median only where NYS DOL publishes none.

To change the limit, edit `RSE_MAX` in `build/build_data.py`.

## Choosing jobs for the sentences

For each household, the tool takes the income limit for that household size and looks only at jobs with a reliable local median wage.

- **One earner:** the job whose median wage is closest to the limit without going over it.
- **Two earners:** the pair of different jobs whose combined median wages are closest to the limit without going over it.

Full-time medians in the list start at about $34,000, so at 30% and 50% of AMI they often exceed the limit. The tool then steps down in this order:

1. **Two earners, one half-time.** A full-time earner plus a half-time earner in a different job. Half-time means 20 hours a week (1,040 hours a year), and the tool estimates half-time pay as half of the job's full-time median.
2. **Two half-time earners**, estimated the same way.
3. **Minimum wage.** This applies when two half-time jobs still exceed the limit, or when no full-time job fits a one-earner household. The sentence states that a minimum wage earner would be eligible, full-time where the limit allows it and otherwise part-time, with the most weekly hours. The detail line gives the most weekly hours at the minimum wage that stay within the limit: the limit ÷ (the hourly minimum wage × 52), rounded down.

Each half-time or minimum wage sentence carries a footnote explaining the estimate.

## Minimum wage

`build/minimum_wage.json` holds New York State's minimum wage, effective January 1, 2026: $17.00 an hour in New York City, Long Island and Westchester County, and $16.00 elsewhere ([NYS Department of Labor, Minimum Wage](https://dol.ny.gov/minimum-wage-0)). The Governor's office states that the statewide rate does not change on January 1, 2027 ([New York State Minimum Wage for 2027](https://governor.ny.gov/new-york-state-minimum-wage-2027)). The state publishes no data feed for these rates, so a person must update the file when they change. The build prints a reminder when the file's effective year is older than the current year.

## The jobs

`build/occupations.json` lists 28 jobs in 11 groups, by 2018 Standard Occupational Classification (SOC) code. The list covers the nine groups in the original brief, plus retail sales and transportation jobs of the kind NYC uses in its housing reports. Taxi drivers (SOC 53-3054) were replaced with shuttle drivers and chauffeurs (53-3053), because BLS publishes no taxi driver wage for any New York area, including the New York City area.

## Checks before publishing

The build stops without writing anything if:

- the HUD data does not cover all 62 counties, a limit is missing, or limits do not rise from 30% to 50% to 80%;
- fewer than 90% of jobs have a statewide BLS median;
- any wage area has local wages for fewer than half of the jobs;
- a median wage falls outside $15,000 to $400,000;
- the HUD year goes backward.

A failed run leaves the last good data live, and GitHub emails the repository owner.
