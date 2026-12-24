# Evaluation

Everything here is worked out by [`scripts/evaluate.py`](../scripts/evaluate.py), about an hour on two cores,
and kept in [`results.json`](results.json). These are modelled trips on a surveyed network. Nobody has
driven the plan.

## Against today, and against simpler plans

Averages for each of the 206,081 riders an hour in the morning peak, door to door, after passengers
and crowding have settled:

| Plan | Minutes | Median | Waiting | Walking | Riding | Vehicles boarded | Save over 5 min | Lose over 5 min |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Today | 57.7 | 55.3 | 8.5 | 19.8 | 29.3 | 1.72 |  |  |
| 10 new lines between the busiest pairs of places, service moved around them | 51.7 | 49.7 | 5.5 | 18.0 | 28.2 | 1.76 | 41% | 1.0% |
| Service moved, no new line | 52.2 | 50.2 | 5.6 | 18.3 | 28.3 | 1.74 | 38% | 1.0% |
| **Service moved and the 10 lines Masar found** | 49.5 | 47.2 | 4.7 | 17.7 | 27.1 | 1.77 | 47% | 0.6% |

All four use the same vehicles.

* **Moving service does most of the work.** It saves 5.5 of the 8.2 minutes. It needs no new street, stop or licence for a new
  line, only different numbers of vehicles on routes that already run.
* **Which new lines matters.** The same number of lines between the pairs of places with most trips, the way a
  planner might first draw them, saves 0.5 minutes more than moving service. The lines Masar found save 2.7.
* **Vehicles are less full.** The fullest line carries 1.62 times its places today and 1.15 with the plan.

An average person can reach 23% of the city's jobs within an hour today, and 39% with the plan.

## If routes may not lose much

The full plan is bold: it halves the service of three routes in four to run the others more often. The same
new lines, when no route may lose more than a share of its service:

| No route loses more than | Minutes | Saved for each rider | Lose over 5 min |
|---|---:|---:|---:|
| A tenth | 53.3 | 4.4 | 0.6% |
| A quarter | 51.0 | 6.7 | 0.5% |
| Half (the plan) | 49.5 | 8.2 | 0.6% |

A tenth already gives 53% of the saving, and is the version to start a conversation with.

## If the model of trips is wrong

Nobody has published how many people travel between each two places in Cairo, so the trips are modelled. The
plan was made for one set of trips. Here it is tested, unchanged, on six others:

| What is different | Today | Plan | Saved | Lose over 5 min |
|---|---:|---:|---:|---:|
| Half as many riders | 58.3 | 50.8 | 7.5 | 1.1% |
| Half as many again | 57.3 | 49.6 | 7.7 | 1.1% |
| Much shorter trips | 51.0 | 44.8 | 6.3 | 0.8% |
| Much longer trips | 63.1 | 53.7 | 9.5 | 0.7% |
| Trips to where people live, not to jobs | 59.2 | 50.8 | 8.4 | 1.1% |
| Waiting feels no worse than riding | 62.8 | 51.5 | 11.3 | 1.3% |

It saves between 6.3 and 11.3 minutes in all of them. These changes are large, but they are changes to one
kind of model. They say the plan does not hang on its exact numbers. They do not say the numbers are right.

## Who gains

People are put in five equal groups by what their homes lack (a sewer, a tap inside, natural gas) in the 2017
census:

| | Minutes today | Saved | Riders for each 1,000 people |
|---|---:|---:|---:|
| Lack least | 57.7 | 7.9 | 12.9 |
| Second | 58.1 | 7.7 | 12.5 |
| Third | 59.4 | 9.6 | 11.1 |
| Fourth | 57.4 | 8.7 | 9.1 |
| Lack most | 49.6 | 4.8 | 5.2 |

**The poorest fifth gains least.** Fewer recorded routes reach them, so fewer of them ride in the model at all,
and a plan that only moves existing vehicles to where riders are does little for people whom no route
reaches. The planner was not told to correct this, and the page says it openly.

## What was checked, and how

| Part | Checked against |
|---|---|
| Strategies for one destination | The optimum of the linear program from a general solver, on random towns |
| The saving from one more vehicle | Small real changes in service, crowding included |
| Passengers | Everyone arrives, and waiting, walking and riding add up to the total |
| The price of a new line | What the line really saves when a first vehicle is put on it |
| Vehicles | No kind of vehicle ever exceeds its number today, on random towns |
| The feed | MobilityData's GTFS validator 7.1.0: no errors |
| The page | A real browser at 390 and 1,440 pixels, both languages, served and from disk |

## What this cannot show

* The survey is from 2020 to 2022. Routes, fares and streets have changed, and the monorail is missing.
* Vehicles are assumed to be able to change route overnight. In the street they belong to people with licences.
* Travel times are the surveyed ones. More vehicles on a street would slow it, and that is not modelled.
* Only the morning, seven to nine, on a working day.
