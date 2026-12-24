# Related work

What has been done, and where Masar stands beside it. This was searched for in December 2026; if
you know of something missing, please open an issue.

## Greater Cairo

* **JICA, CREATS (2002–2003)**, the master plan study for Greater Cairo, planned rail, tram and
  bus corridors and studied reorganising the bus authority's lines in the eastern sector around
  an upgraded tram ([Phase II, volume III][creats]). It worked with the public buses, from
  counts and surveys that are now more than twenty years old.
* **ITDP (2015)** assessed corridors for [bus rapid transit][itdp], which would build a few fast
  lines rather than rearrange the many that exist.
* **[Integrating underground line design with existing public transportation systems][ring]
  (*Expert Systems with Applications*, 2021)** chose a circular metro line for Greater Cairo by
  the number of transfers it saves, over 16 zones, three metro lines and twelve bus lines.
* **[Kotaem, Ohmori and Mosa][kotaem] (*Urban and Regional Planning Review*)** measured how
  planned lines would change coverage and travel time in Greater Cairo with OpenTripPlanner and
  GTFS. The lines are given; nothing is optimised.
* **Transport for Cairo and NUMO, [*All Possible Commutes*][tfc]**, measured access to jobs in
  Cairo and other cities. Masar uses the network and census they prepared, and checks its own
  measure of access against theirs.

No published study was found that moves the whole surveyed fleet of Greater Cairo, microbuses
included, or that generates new lines for it.

## Informal transport elsewhere

* **[Adegbindin, Dietrich and Pender (2026)][nairobi]** choose which of Nairobi's matatu routes to
  run and how often, under uncertain travel times, with 1,000 vehicles. Riders are assigned to
  7,319 itineraries of at most one change; waiting is half the headway of each boarding, and
  capacity is a limit rather than something riders react to. The authors take existing routes only.
  Their treatment of unreliable travel times is something Masar lacks.
* **[Angurini and Venter (2025)][rustenburg]** use GPS traces from minibus taxis in Rustenburg to
  show how service gathers on a few streets, the pattern that moving vehicles tries to undo.

## Methods

* **Strategies.** Spiess and Florian (1989) gave the assignment used here; Cepeda, Cominetti and
  Florian (2006) added crowding.
* **Frequencies.** Mohring (1972) gave the square-root rule; Furth and Wilson (1981) set
  frequencies under a fleet limit; Constantin and Florian (1995) optimised them against
  strategies by descent, which is the closest relative of the planner here.
* **Lines.** Borndörfer, Grötschel and Pfetsch (2007) introduced column generation for line
  planning, with passengers routed freely on paths. Kepaptsoglou and Karlaftis (2009) review the
  many heuristics.
* **Fairness.** [Rumpf and Kaul (2021)][rumpf] reallocate buses for equal access to social
  services. Masar plans for total time and then reports who gains.

[creats]: https://openjicareport.jica.go.jp/pdf/11781044_03.pdf
[itdp]: https://itdp.org/wp-content/uploads/2016/06/ITDP_Greater-Cairo-BRT-Prefeasibility-Study.pdf
[ring]: https://doi.org/10.1016/j.eswa.2020.114183
[kotaem]: https://www.jstage.jst.go.jp/article/urpr/12/0/12_126/_article/-char/en
[tfc]: https://github.com/transportforcairo/wri-numo_access-analysis
[nairobi]: https://arxiv.org/abs/2611.37662
[rustenburg]: https://repository.up.ac.za/items/58d67930-c4aa-40ff-8229-1e9490449ee7
[rumpf]: https://arxiv.org/abs/2106.06881
