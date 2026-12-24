# Running it

There are three ways, from lightest to fullest.

## The page alone

`docs/` is the whole page: no build step, no server code, no outside requests. GitHub Pages serves
it from the `main` branch, and it also opens from disk by double-clicking `docs/index.html`.

It answers any trip from a table of minutes between every census area and every job centre, a byte
each, worked out in advance.

## With live directions

```bash
pip install .
masar serve                      # http://127.0.0.1:8000
```

The same page, plus which vehicles to take, worked out for each question. The first start downloads
the sources (45 MB) and settles passengers under today's services and the plan's, about four minutes
on two cores. Results are kept in `data/`, so the next start takes seconds. Until it is ready the page
works and `/healthz` answers 503.

| Path | Answer |
|---|---|
| `/` | The page |
| `/api/trip?from=Helwan&to=Maadi` | The likeliest way, today and with the plan, as JSON |
| `/healthz` | `{"ready": true}` once passengers have settled |

It listens on this computer only. Pass `--host 0.0.0.0` to open it to a network, behind a proxy that
adds TLS.

## In a container

```bash
docker compose up
```

The container runs as an ordinary user with every Linux capability dropped and a read-only file
system; only the `/data` volume can be written. Each release also publishes the image:

```bash
docker run -p 8000:8000 -v masar:/data ghcr.io/mustafa-elsherif/masar-cairo
```

It needs about 1 GB of memory. More cores make the first start faster; after that one is enough.

## In a trip planner

```bash
masar gtfs plan.zip
```

This writes the plan as a GTFS feed, with headways over the morning peak and the streets each line
follows. It opens in OpenTripPlanner, QGIS and anything else that reads GTFS. Every push checks the
feed with [MobilityData's validator](https://github.com/MobilityData/gtfs-validator) and fails on any
error. The feed is a proposal, not a running service: do not load it into anything riders rely on.

## Planning again

```bash
masar plan --lines 30            # about 20 minutes on two cores
python scripts/evaluate.py       # about an hour
pip install ".[map]" && python scripts/make_map.py && python scripts/export_page.py
```

A new plan is written to `data/plan.json` and used from then on instead of the one that comes with
the package. Delete it to go back.
