# Data

Masar downloads its sources when it needs them, pinned to one version and checked by SHA-256.
None is stored in this repository.

| What | From | Licence |
|---|---|---|
| Bus, minibus and microbus routes and stops (GTFS), in a feed dated 2020 to 2022 | [Transport for Cairo][tfc], commit `ac9cc43` | None stated, so not republished here |
| Metro lines 1–3 (GTFS) | The same | None stated |
| People by 400 m hexagon, estimated jobs | The same | None stated |
| 2017 census by shiyakha: people, sewer, water, gas | CAPMAS, prepared in the same repository | None stated |
| Published results on access to jobs, used only to check the model | The same | None stated |
| People on the map's background, 30 m cells | [High Resolution Settlement Layer][hrsl], Meta and CIESIN | CC BY 4.0 |
| The Nile, canals and lakes on the map | [OpenStreetMap][osm] contributors, through Overture Maps 2026-12-16.0 | ODbL 1.0 |
| Names of places on the map | Overture Maps divisions, 2026-12-16.0 | ODbL 1.0 |

An earlier, smaller version of the route survey, dated July 2019, is published under CC BY 4.0 in
[GCR-Transit-Data][gcr], "created by Transport for Cairo ’TfC' under the 'Public Transit in the
GCR – Mapping Central and Inner Cairo' project sponsored by the World Bank".

Masar is not affiliated with Transport for Cairo, CAPMAS or any transport operator.

## What this repository does contain

Results: how much service each recorded route gets under the plan (`src/masar/plan.json`),
averages for each census area (`docs/data.js`, `docs/pairs.js`), and pictures of the network
(`docs/map/`). `masar gtfs` writes the full plan as a feed on your own computer, from files you
download yourself.

## What the data cannot say

* The feed is dated 2020 to 2022. Routes have changed since, and the light rail to the New Capital
  (2022) and the East Nile monorail (2026) are not in it.
* Not every microbus was recorded, and tuk-tuks are not in the feed at all.
* Jobs are estimated, not counted.
* The 2017 census is almost ten years old. New Cairo, Badr and the rest of the eastern cities
  have grown quickly.

[tfc]: https://github.com/transportforcairo/wri-numo_access-analysis
[hrsl]: https://registry.opendata.aws/dataforgood-fb-hrsl/
[osm]: https://www.openstreetmap.org/copyright
[gcr]: https://github.com/transportforcairo/GCR-Transit-Data
