<div align="center">

# VoiceCover Studio

**Self-hosted AI song covers. Train a model of your own voice, then sing any song in it.
Runs in Docker; GPU training and conversion run on your own Google Colab, so you need no local GPU.**

<img alt="License" src="https://img.shields.io/badge/license-MIT-blue.svg">&nbsp;
<img alt="Docker" src="https://img.shields.io/badge/docker-ready-2496ED?logo=docker&logoColor=white">&nbsp;
<img alt="Python" src="https://img.shields.io/badge/python-3.12-3776AB?logo=python&logoColor=white">

English&nbsp;|&nbsp;[日本語](README.ja.md)&nbsp;|&nbsp;[简体中文](README.zh.md)

<!-- Demo goes here. Add docs/assets/demo.gif (15-30s: separate -> convert -> mix) and a
     before/after audio sample, or a screenshot of the UI. For an audio project this is the
     single most important thing for attracting users. -->
*A demo GIF and before / after audio samples will go here.*

</div>

---

## What it does

VoiceCover Studio turns any song into a cover sung in your own voice. Record or upload voice
clips, train an RVC model on your Colab GPU, then convert a song's vocal to your voice and mix
it back with the instrumental — all from a local web app.

Unlike hosted voice-cover services, everything runs on your side. The app, the database, and
your audio stay on your machine, and the GPU work runs on **your** Colab session — not a third
party's servers.

## Features

| Capability | What you get |
| --- | --- |
| Full cover pipeline | Separate a song into vocal and instrumental, convert the vocal, mix it back |
| Your own voice model | Record in the browser or upload clips; they are auto-cleaned into a dataset |
| No local GPU needed | Training and voice conversion run on your own Google Colab over HTTP |
| Fully self-hosted | App, database, and files stay local; nothing is sent to a third party |
| Background job queue | Jobs run in a worker process — close the browser and they keep going |
| One command to start | Docker Compose brings up the app, the worker, and the database together |

## How it works

```
Browser (React)              Your machine                       Google Colab (yours)
     |                            |                                     |
     |  submit job (HTTP)         |                                     |
     +--------------------------> [ FastAPI app ]                       |
                                  |   |                                 |
                                  |   +--> [ PostgreSQL job queue ]     |
                                  |            ^  SKIP LOCKED           |
      local CPU:                  |            |                        |
      separate / clean / mix  <-- [ Worker ] --+--- train / convert ---+--> GPU
                                       |  (HTTP)
                                       +--> results saved under ./data
```

The app submits jobs and serves the UI. A worker pulls jobs from PostgreSQL and runs them:
separation, cleanup, and mixing on local CPU; training and voice conversion on your Colab GPU.
Job state lives in the database; files live under `./data`.

## Quick start

Requirements: Docker and Docker Compose, plus a Google account for Colab.

1. Clone the repository and set a database password:

   ```bash
   git clone <your-fork-url> voicecover && cd voicecover
   cp docker/db/.env.example docker/db/.env      # then edit POSTGRES_PASSWORD
   ```

2. Start the stack (app, worker, and database):

   ```bash
   docker compose --env-file docker/db/.env -f docker-compose.local.yml up -d --build
   ```

3. Create the tables (first run only):

   ```bash
   docker compose --env-file docker/db/.env -f docker-compose.local.yml \
     exec app sh -c "cd src/voicecover_db && alembic upgrade head"
   ```

Open **http://127.0.0.1:8000**. If port 8000 is in use, set `APP_PORT` in `docker/db/.env`.

## Connect your Colab GPU

Training and conversion need a GPU, which you provide through your own Colab session.

1. Open [`notebooks/voicecover_colab.ipynb`](notebooks/voicecover_colab.ipynb) in Google Colab
   and select a GPU runtime.
2. Run the setup cell, then the **API server** cell. It prints a public URL.
3. In the app, open **Settings**, paste that URL, and save.

The app now sends training and conversion jobs to your session.

## Usage

1. **Add voice data.** Record with the on-screen prompts or upload clips. They are analyzed and
   cleaned into a dataset for one speaker.
2. **Train.** Pick a voice and start training. The dataset is sent to your Colab, and the finished
   model is downloaded back.
3. **Make a cover.** Upload a song, separate it, convert the vocal to your voice, then mix and
   download the result. Conversion is tunable per song: pitch, index rate, protect, and volume envelope.

## Configuration

| Setting | Where | Default |
| --- | --- | --- |
| App port | `APP_PORT` in `docker/db/.env` | `8000` |
| Database password | `POSTGRES_PASSWORD` in `docker/db/.env` | required |
| Database host port | `POSTGRES_PORT` in `docker/db/.env` | `5432` |
| Data directory | `VOICECOVER_DATA` | `./data` |

Running without Docker? Start the worker yourself:

```bash
python -m voicecover.worker            # long-running
python -m voicecover.worker --once     # drain the queue and exit (cron / Task Scheduler)
```

## Security and scope

> VoiceCover Studio is a single-user, local tool. It has no authentication and CORS is open.
> Run it on localhost or a trusted network, and do not expose it directly to the internet —
> anyone who can reach it can operate it and read your files. Your Colab URL and key are stored
> in plaintext under `./data`.

Multi-user and hosted "voice marketplace" support is a future direction, described in
[docs/PLAN_marketplace.md](docs/PLAN_marketplace.md). It is not implemented yet.

## Status and roadmap

Working today: the local Docker stack, a database-backed job queue and worker, the full
train / convert / separate pipeline, idempotent job submission, and stale-job recovery.

Planned:

- Multi-worker safety and job cancellation
- Storage abstraction (local files to object storage)
- Authentication and multi-tenant support for a hosted marketplace

## Contributing

Contributions are welcome. Good first areas: documentation, a demo GIF, job cancellation, and
the storage abstraction. For a dev setup, start the database with `./scripts/db.ps1 up`, then run
the backend and frontend locally (see [docs/](docs/)). Please open an issue to discuss larger changes.

## Responsible use

Only train on voices you have the right to use, and only convert songs you are licensed to.
Outputs are AI-generated — say so when you share them. You are responsible for how you use this software.

## License

MIT (proposed). A `LICENSE` file will be added on release.
