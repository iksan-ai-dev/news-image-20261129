[![make.fun · news-image-20261129](https://make.fun/badge/news-image-20261129.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![rank](https://make.fun/badge/news-image-20261129/iksan-ai-dev/news-image-20261129/rank.svg)](https://make.fun/bounty/news-image-20261129/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)
[![reward](https://make.fun/badge/news-image-20261129/iksan-ai-dev/news-image-20261129/reward.svg)](https://make.fun/bounty/news-image-20261129?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261129)

# The World Page — Sunday 29 November 2026

A 1024×1024 world-news page for one day, rendered from a single Python file with the
standard library and Pillow. No numpy, no external assets, no network.

```
python3 build.py            # writes entry.png
python3 build.py --debug    # writes entry.png and prints every hard check
mkdir -p out && MAKEFUN_OUTPUT_DIR=out node main.ts
```

## What it is

One day's news, filed by region and beat, in three tiers so that breadth does not cost
legibility:

| Tier | What | Count |
|---|---|---|
| 1 | Lead band — Spain votes: illustrated scene, 30px headline, standfirst, red stat, three bullets | 1 story |
| 2 | Eight main cards — badge, status chip, topic chip, kicker, 17px headline, red stat, body, source, vector scene | 8 stories |
| 3 | Dense briefs grid — four columns, one line each, 10px (9px where the column demands it) | 32 stories |
| — | UTC tick strip | 5 items |

**46 stories · 12 regions · 14 fields.**

Regions: Central America, East Africa, East Asia, Eastern Europe, Europe, Middle East,
North Africa, North America, Oceania, South America, South Asia, Southeast Asia.

Fields: conflict, cyber, diplomacy, disaster, economy, elections, environment, health,
justice, migration, politics, security, society, sport.

## The day

The lead is Spain's snap election: 38.7m eligible, polls 08:00–19:00 UTC, the PP ahead
and Vox possibly entering national government for the first time since 1975.

The eight cards are the day's most consequential stories after that:

1. **Taipei** — the KMT holds Taipei and takes 11 of 22 posts; the DPP doubles its map;
   the nuclear referendum passes 7,434,677 to 4,557,768.
2. **Tehran** — the Revolutionary Guard says two more tankers were mined off Hormuz;
   Washington calls it a fabrication; the rial is at a low. Filed as a CLAIM.
3. **Moe Bye** — strikes kill 21 at a wedding in Myanmar; 60 die in three days of raids.
4. **Kunar** — the school-blast toll stands at 10 dead and 110 hurt, most of them children.
5. **Los Angeles** — an M5.0 quake off Manhattan Beach, 40+ aftershocks, no major damage.
6. **Melbourne** — the Coalition takes Victoria; Jess Wilson, 36, is premier-elect.
7. **Bern** — four referendum questions: pensions, fireworks, a couple's tax, arms exports.
8. **Bologna** — Spain and Italy meet in the Davis Cup final.

The briefs carry Gaza, Brussels, Khartoum, Manila, Buenos Aires, Washington, Kampala,
Riyadh, Lima, El Hierro, Karachi, the Falklands, Whitehall, London, Paris, Sao Paulo,
New Delhi, Beijing, Kuwait, Wellington, Tegucigalpa, Queensland, Montevideo, Manchester,
Nizhyn, Tirana, Sanaa, Minsk, Russia, Ankara, Bogota and Reykjavik.

The tick strip carries the Qatar Grand Prix, Eisenkot's challenge to Netanyahu before the
6 December deadline, the daylight drone attack on Kyiv, the Davis Cup final and the close
of polls in Madrid.

## How the page keeps itself honest

Every item carries a status word, defined in the legend row:

- **LIVE** — under way today
- **CONFIRMED** — officially confirmed
- **REPORTED** — reported, not confirmed
- **CLAIM** — one side's assertion
- **OFFICIAL** — state or court statement

So the Hormuz tanker claim is labelled CLAIM and its body says Washington called it a
fabrication; the Myanmar toll is REPORTED; the Kunar toll is CONFIRMED because it is an
official update. Nothing asserted by one side is presented as established fact.

The date-check box states what is and is not on the page: every item is filed to
29 November, and the Kunar toll is today's update to Saturday's blast. Black Friday
(27 Nov), the Kunar blast itself (28 Nov) and the COP31 opening (22 Nov) are excluded.

## Design decisions worth naming

- **The refinery strike is filed under Russia, not Krakow.** The drone was Ukrainian and
  the refinery is Russian; filing it under Krakow would put a Russian strike in Poland.
  A hard check fails the build if `Krakow` is ever paired with `refinery`.
- **Place labels never contradict their story.** A check rejects a Qatar Grand Prix item
  filed under Israel, and a Sanaa item that mentions neither a Saudi strike nor a strike.
- **Nothing is truncated.** Each brief is measured against its column at 10px, dropped to
  9px if needed, and the build fails with a named warning if even 9px will not fit. There
  is no ellipsis anywhere on the page.
- **Type is never shrunk to hide a fit problem.** Headlines start at 17px and the build
  reports any that land below it; bodies start at 11px; the smallest type on the page is
  9px.
- **Counts are derived, not typed.** The masthead, the footer line and the briefs header
  all read `len()` off the data at render time, so they cannot drift from the content.
- **The lead illustration is drawn, not placed.** Polling station with a striped awning, a
  queue of eight voters, a ballot box with a slip going in, the Spanish flag in red and
  yellow, a skyline with lit windows, and a low sun in the clear corridor above the roofs.

## Hard checks (`--debug`)

All 23 must pass; the build exits non-zero otherwise.

| Check | This build |
|---|---|
| size 1024×1024 | 1024×1024 |
| bytes < 1 MiB | ~201 KiB |
| stories ≥ 36 | 46 |
| regions ≥ 10 | 12 |
| fields ≥ 10 | 14 |
| badges 1..8 continuous | [1..8] |
| masthead counts derived | 46 stories |
| standfirst places have cards | Hormuz/Taiwan/Victoria → Tehran/Taipei/Melbourne |
| no dead band > 16px | worst gap 8px |
| no text past margin | 0 offenders |
| no ellipsis | 0 |
| no text collision | 0 |
| no text over a scene | 0 |
| no card overlap | 0 |
| card text inside its card | 0 spills |
| tick strip and footer contained | ok |
| ink 24–42% | ~31.5% |
| colours@128 > 5,000 | ~5,520 |
| smallest font ≥ 9px | 9px |
| no fit warnings | 0 |
| breadth: required stories | 0 missing |
| no place/story contradiction | none |
| proper nouns spelled | all present |

The breadth check is a literal list: it fails the build if any of the day's named stories
is absent — the Taiwan count and referendum figures, the Hormuz claim, the Myanmar
wedding and the 60 dead, the Kunar toll, the Manhattan Beach quake and its aftershocks,
Victoria and Wilson, the four Swiss questions, the Davis Cup, the Qatar Grand Prix, and
each named city from Gaza to Nizhyn.

## Files

- `build.py` — the whole page: palette, fonts, nine vector scenes, the data, the renderer
  and the check pass. ~1,100 lines.
- `entry.png` — the rendered page, 1024×1024.
- `main.ts` — Node 22, copies `entry.png` to `/output/entry.png` (or `$MAKEFUN_OUTPUT_DIR`),
  exits non-zero if the file is missing or the copy fails, and reports any gate limit the
  picture is past on stderr.

## Fonts

Liberation Serif and Liberation Sans from `/usr/share/fonts/truetype/liberation/`, chosen
because they are metric-compatible with Times and Arial and are present on any Debian or
Ubuntu image without an install step.
