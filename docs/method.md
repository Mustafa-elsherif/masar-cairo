# Method

Masar answers one question: with the vehicles Greater Cairo already has in the morning peak,
which routes should run, and how often, so that people spend least time getting to work?

Four pieces depend on each other: who travels, how they choose vehicles, how full the vehicles
get, and where vehicles should go. This page explains each, and why it was done that way.

## 1. The network as it was surveyed

Transport for Cairo recorded 930 bus, minibus and microbus routes. Of these, 925 run between
07:00 and 09:00, beside the three metro lines. Every departure in those two hours is counted,
which gives each line a number of vehicles an hour and a running time between stops. A line is
one route in one direction: there are 1,610, stopping at 37,978 places in all.

A route's vehicles follow from its service: vehicles an hour × round trip in hours × 1.15 for
time standing at the ends. That number is the budget. The planner may move it, never exceed it.

People live in 9,564 hexagons holding 19.2 million people (2017 census), and 5.1 million
estimated jobs are gathered into 278 centres. Everyone may walk up to 1.2 km in a straight line
to a stop, 0.5 km between stops, or 2.5 km the whole way; streets make each walk 1.3 times
longer than the straight line.

## 2. How people choose

Nobody in Cairo waits for "the 7:40". They stand at the stop and take the first vehicle worth
taking. That is an **optimal strategy** (Spiess and Florian, 1989): at every stop, a set of
lines worth boarding, chosen so that the expected journey is shortest. If the lines in the set
bring $F$ vehicles an hour between them, the wait averages $60/F$ minutes, and each line takes
its share $f/F$ of the riders.

For one destination, the best strategy from every stop solves a linear program. It is solved by
settling stops outwards from the destination in order of cost, then sending riders back through
them. Waiting and walking feel twice as long as riding, and each boarding costs five minutes,
values in the range that planners commonly use.

Two properties matter for what follows, and both are tested:

* The cost equals the optimum of the linear program (checked on random towns against a general
  solver, `tests/test_assign.py`).
* The derivative of the total cost by any line's service has a closed form: at each stop,
  riders × (cost of boarding this line − average cost there) / $F$. It is checked against small
  real changes.

The whole city, 278 destinations × 9,564 homes, takes 1.8 seconds on two cores.

## 3. Full vehicles

A packed microbus passes people by. Here, the service a rider sees shrinks as vehicles fill:

$$\text{seen} = f\,(1 - z^4),\qquad z = \frac{\text{passengers on board when leaving}}{f \times \text{places}}$$

so a half-full line is almost unaffected and a full one almost disappears. People then wait
longer, walk further or take something else, which changes who is on board. The balance is
found by averaging successive assignments, as in Cepeda, Cominetti and Florian (2006). At rest,
the service seen changes by about 0.2% from one round to the next.

Adding a vehicle to a crowded line helps twice: people wait less, and more of them get on. The
derivative used by the planner includes both.

## 4. Who travels

No count of trips between places is public, so trips are modelled: people go to jobs, less often
the longer the journey (a gravity model). It is tied to the ground in two ways.

* **Length.** How fast trips thin out with distance is set so that journeys match the World
  Bank's survey of 1,534 public transport users in Cairo in early 2021: a median of 52 minutes
  for women and 60 for men, in 1.6 and 1.8 vehicles. The model gives 55 minutes and 1.73.
* **Number.** The survey of routes missed some microbuses. Riders whom the recorded vehicles
  could not possibly carry are taken to use the missing ones and are left out. What remains,
  206,081 people an hour, is what the recorded network does carry, and every plan must carry the
  same people between the same places.

## 5. Moving vehicles between routes

If one more vehicle would save more on route A than on route B, move it. The planner does this
for all routes at once: each route's service is multiplied by the square root of what one more
vehicle there would save, scaled so that each kind of vehicle keeps its total. With one route
and no crowding this is Mohring's (1972) square-root rule; here the riders re-choose after every
step, so passengers, crowding and service settle together.

Limits keep the plan runnable:

* Vehicles never change kind. An eight-seat Suzuki cannot take over a bus line, and the metro is
  left as it is.
* No recorded route loses more than half its service, and none gets more than three times as much.
* No route runs more often than the busiest does today, one vehicle a minute.

## 6. New lines

Between the 320 busiest termini there are tens of thousands of possible lines. Trying each would
take months, but most can be ruled out by price. This is **column generation**, used for line
planning by Borndörfer, Grötschel and Pfetsch (2007) with passengers on fixed paths. Here the
prices come from strategies instead.

1. The balance on the current network says, for every stop and destination, how long people still
   have to go and how much service they see. At each stop of a line that does not exist, some
   riders would find it worth boarding, and each would save the difference. Adding this up gives
   what the line would save at first, checked against real assignments in `tests/test_plan.py`.
2. Its vehicles must come from somewhere. They are charged at what they save where they are now.
3. The six best lines by price, no two over mostly the same streets, are each **tried for real**:
   the line is added, vehicles are taken from others, and riders settle again. The best is kept
   if it saves at least 0.02 weighted minutes a rider, compared with changing nothing.
4. Repeat, until no line is worth it.

The third step matters. A price counts only riders who are already at the line's stops, not
those who would walk to it or change to it, so it sees less than a line is worth. Stopping on
price alone gives up too early.

Every new line follows stretches that recorded lines already drive, at the median speed recorded
there. None needs a street that a microbus does not use today.

## What is new here

Each part has a literature, listed in [related work](related-work.md). What this project adds:

* Prices for lines nobody runs, taken from **strategies under crowding**, so that a line is judged
  by riders who take whichever vehicle comes first, not by a fixed path.
* The whole surveyed network of a city of 19 million, formal and informal together, with each
  kind of vehicle kept to its number.
* An evaluation that tries to break the plan: six other sets of trips it was not made for, a
  simpler plan to beat, gentler limits, and who gains by what their homes lack.

## References

* Alam, M. M. and Bagnoli, L. (2023). *Ten Thousand Steps in Her Shoes: The Role of Public
  Transport in Women's Economic Empowerment*. World Bank.
* Borndörfer, R., Grötschel, M. and Pfetsch, M. E. (2007). A column-generation approach to line
  planning in public transport. *Transportation Science*, 41(1), 123–132.
* Cepeda, M., Cominetti, R. and Florian, M. (2006). A frequency-based assignment model for
  congested transit networks with strict capacity constraints. *Transportation Research Part B*,
  40(6), 437–459.
* Mohring, H. (1972). Optimization and scale economies in urban bus transportation. *American
  Economic Review*, 62(4), 591–604.
* Spiess, H. and Florian, M. (1989). Optimal strategies: a new assignment model for transit
  networks. *Transportation Research Part B*, 23(2), 83–102.
