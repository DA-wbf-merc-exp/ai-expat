# AI Expat

A job board for AI training work, for generalists and subject-matter experts.
Roles are gathered once a day from the platforms' own public job pages, put into
one consistent format, and published as a fast static website.

> You're entering a new digital AI-first world. We're helping you get paid for
> sharing the knowledge AI needs to advance.

## How it fits together

| Part | What it does |
| --- | --- |
| `crawler/` | Reads each platform's public job pages and writes `data/jobs.json`. One small adapter per platform in `crawler/sources/`. |
| `config/referrals.json` | **Your referral links.** The only file you need to edit to earn referral credit. |
| `config/platforms.json` | The platform directory: where each platform's jobs come from, plus the "how to get in" notes shown on the site. |
| `config/site.json` | Site name, tagline, your domain and contact email. |
| `site/` | Page templates, styling, the job-board script and the logo. |
| `build.py` | Turns the data and templates into the finished website in `dist/`. |
| `.github/workflows/daily.yml` | Runs the crawl and republishes the site every day, for free, on GitHub. |

## Run it on your computer

You need Python 3.10 or newer.

```powershell
pip install -r requirements.txt
```

```powershell
python -m crawler.run
```

```powershell
python build.py
```

```powershell
python -m http.server 4173 --directory dist
```

Then open http://localhost:4173.

The first crawl takes about ten minutes because it reads each role's own page
once. After that only new roles are read, so a daily run takes a minute or two.

## Add your referral links

Open `config/referrals.json`. Each platform has two optional values:

- `signup_link`: your full referral link for joining the platform. Used on every
  "Join" button for that platform.
- `job_link_suffix`: text added to the end of every job link from that platform,
  for platforms whose referral code works on any job page.
  Example: `referralCode=abc123`.

How the "Apply" button on a job is chosen:

1. If `job_link_suffix` is set, the button goes to that exact job with your code attached.
2. Otherwise, if `signup_link` is set, the button goes to your sign-up link.
3. Otherwise the button goes to the job as crawled.

Leave a value as `""` to switch it off. After editing, run `python build.py`
(or just push the change to GitHub and the site rebuilds itself).

Buttons that carry a referral link are labelled as such on the site and marked
`rel="sponsored"`, which is what advertising rules and search engines expect.

## Publish it and keep it updated daily (GitHub Pages)

1. Create a repository on GitHub and push this folder to its `main` branch.
2. In the repository: **Settings → Pages → Build and deployment → Source: GitHub Actions**.
3. In **Actions**, open "Daily crawl and deploy" and press **Run workflow** once.

From then on the site re-crawls and republishes itself every day at 05:17 UTC.
To use your own domain, add it under **Settings → Pages → Custom domain** and
put the same address in `config/site.json` as `site_url`.

If a platform cannot be reached on a given day, its roles from the previous day
are kept (for up to five days) so the board never empties because of one outage.

## Add another platform

- **Hires through Lever or Workable?** No code needed. Copy the `rws` (Lever) or
  `mindrift` (Workable) entry in `config/platforms.json` and change the
  `board` / `account` name. Use `include` / `exclude` to keep only the AI
  training roles.
- **Anything else:** add a file in `crawler/sources/` with a
  `fetch(http, cfg, ctx)` function that returns jobs built with `make_job(...)`,
  then reference it from `config/platforms.json` as `"source": {"type": "<file name>"}`.
  The existing adapters are short and make good templates.
- **No public job list?** Add the platform with `"source": null`. It appears in
  the platform directory with a Join button but has no jobs on the board.

## What the crawler will and will not do

- It only reads pages and feeds that are public without logging in.
- It obeys each site's `robots.txt`, identifies itself as a bot, and waits
  between requests.
- It never guesses. When a platform does not state pay, countries, project
  length or weekly hours, the site says "Not stated".
- Project length and weekly hours are read from the job description when the
  platform has no separate field for them, so they can occasionally be wrong.
  Every job page links to the original listing.

## Regenerate the logo

```powershell
python tools/make_logo.py
```

The logo is drawn by code (Earth as the main gear of a gear train), so colours,
tooth counts and which side of the globe faces the viewer can be changed at the
top of `tools/make_logo.py`.
