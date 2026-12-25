# Masar · مسار

[![ci](https://github.com/Mustafa-elsherif/masar-cairo/actions/workflows/ci.yml/badge.svg)](https://github.com/Mustafa-elsherif/masar-cairo/actions/workflows/ci.yml)
[![security](https://github.com/Mustafa-elsherif/masar-cairo/actions/workflows/security.yml/badge.svg)](https://github.com/Mustafa-elsherif/masar-cairo/actions/workflows/security.yml)
[![licence: MIT](https://img.shields.io/badge/licence-MIT-1f4b92)](LICENSE)

**The buses and microbuses Greater Cairo already has, moved to where they save people most time.**

[Open the map](https://mustafa-elsherif.github.io/masar-cairo/) · [بالعربية](README.ar.md) · [Method](docs/method.md) · [Evaluation](docs/evaluation.md)

![Red Cairo bus on the 6th of October Bridge, under the title "The same buses and microbuses, where they help more"](docs/images/top.webp)

Every morning about 6,300 buses, minibuses and microbuses run Greater Cairo's recorded routes. Masar
keeps every one of them, and asks two questions. Which routes should they run on? And which lines should
exist that nobody runs today?

It moves service between 925 routes and adds 10 lines, without adding a vehicle:

![Minutes for the average morning trip, door to door. Modelled trips, with the vehicles that run today. Shorter is better.](docs/diagrams/results.webp)

| Average morning trip, door to door | Minutes | Waiting |
|---|---:|---:|
| Today's recorded network | 57.7 | 8.5 |
| 10 new lines between the busiest pairs of places | 51.7 | 5.5 |
| Service moved between routes | 52.2 | 5.6 |
| **Service moved, and 10 lines that Masar found** | **49.5** | **4.7** |

47% of riders save more than five minutes, and 0.6% lose more than five. The share of the
city's jobs that an average person can reach within an hour goes from 23% to 39%.

These are modelled trips, not counted ones. The plan was therefore also tested on six sets of trips it was
not made for, and it saved between 6.3 and 11.3 minutes in all of them. See
[what the model cannot know](#what-it-cannot-know).

![Map of Cairo drawn as asphalt, with services as white paint and new lines in orange](docs/images/map.webp)

## Try it

```bash
pip install "git+https://github.com/Mustafa-elsherif/masar-cairo"
masar fetch                      # 45 MB from Transport for Cairo, checked by hash
masar trip "Shubra El Kheima" Tahrir
masar area Maadi
masar gtfs plan.zip              # the whole plan as a GTFS feed
```

```text
Bahteim, Shubra El Kheima 2 to Garden City, Kasr El Nil, a weekday morning

Today: 71 min
  walk 2 min to Bahteem Square
  wait 13 min at Bahteem Square
  ride 20 min to Kobry Orabi (68% of the time)
       cooperative Bahtim Square - Moassasa Station, or 1 more
  ...

With the plan: 57 min
  walk 2 min to Bahteem Square
  wait 6 min at Bahteem Square
  ride 27 min to Al Khalafawy Square
       minibus Al Sayeda Nafeesa - Isko, or 2 more
  wait 3 min at Khalafawy
  ride 16 min to Opera
       metro Metro Line 2
  walk 2 min to Garden City, Kasr El Nil
```

Names work in Arabic or English, as people say them: `masar trip المطرية "وسط البلد"`. The first question
settles 206,000 riders and takes about four minutes; later ones take seconds.

## How it works

![How it works. 925 routes: As Transport for Cairo recorded them. Riders: Each takes whichever useful vehicle comes first. Crowding: Full buses pass people by, and the model knows. Balance: Vehicles move until the last one helps equally everywhere. Ten new lines: Drawn where they save the most.](docs/diagrams/how-it-works.webp)

1. **Riders take whichever vehicle comes first.** Nobody in Cairo waits for a timetable. At each stop there
   is a set of lines worth boarding, and the best set for every home and every job centre is found exactly
   (*optimal strategies*). The whole city takes 1.8 seconds.
2. **Full vehicles pass people by.** The service people see fades as vehicles fill, so crowding, waiting and
   route choice are settled together.
3. **Vehicles move until the last one helps equally everywhere.** The saving from one more vehicle on a line
   has an exact formula, crowding included, so all 925 road routes are improved at once.
4. **Lines that nobody runs are priced, then tried.** Tens of thousands of possible lines are priced from the
   same solution (*column generation*). The six best are each tried for real, and one is kept only if it saves
   time after paying for its vehicles.

[The method](docs/method.md) explains each step and why. [Related work](docs/related-work.md) says what is
new here and what is not.

## Run it as a service

```bash
docker compose up                # then http://localhost:8000
```

The page then also says which vehicles to take for any trip, from a live solver. The container runs without
root, on a read-only file system, and keeps no record of questions. [More on running it](docs/running.md).

## What it cannot know

* **The network is dated.** The survey is from 2020–2022. Routes have changed, not every microbus was
  recorded, and the monorail is not in it.
* **Trips are modelled.** They are fitted to a World Bank survey of riders, but nobody has published how many
  people go from each place to each other place.
* **It is a morning, not a day.** Only seven to nine o'clock on a working day.
* **It plans vehicles, not people's livelihoods.** Drivers own licences and routes, and live on the fares.
  A plan like this is a place to start talking to them, not an order.
* **The best plan is a bold one.** It halves the service of 75% of routes to run the rest more often.
  If no route may lose more than a tenth, it still saves 4.4 minutes of the 8.2.

## Data

Routes, census and jobs come from [Transport for Cairo](https://transportforcairo.com/) and are downloaded
when needed, not copied here. [Where everything comes from](DATA.md).

## Work on it

```bash
pip install -e ".[dev]" && pytest && ruff check .
python scripts/evaluate.py       # every number above, about an hour
```

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changes](CHANGELOG.md) · [Cite it](CITATION.cff)

MIT licence for the code. Photographs and data keep their own licences, listed on the page and in
[DATA.md](DATA.md).
