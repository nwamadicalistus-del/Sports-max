# Backcourt

A cross-platform (iOS / Android / web) basketball app for managing a player
roster, recording games, tracking player and ball movement with computer
vision, computing stats, and generating per-player video clips.

## What actually works vs. what's scaffolded

Being direct about this up front, because CV-for-sports gets oversold a lot:

**Solid and functional:**
- Player/team roster management (create, list, photo upload)
- Game creation, video upload, and a background processing pipeline
- Real object detection (YOLOv8) + a real multi-object tracker assigning
  persistent IDs to players and the ball across frames
- Jersey-number OCR for linking a tracked ID to a real registered player
- Movement-based stats: possession tracking, distance/speed per player,
  presence intervals used to auto-generate per-player clips
- Live WebSocket streaming from the mobile/web camera for a real-time
  tracking overlay during recording
- ffmpeg-based clip cutting per player from presence intervals

**Deliberately heuristic, flagged for human review, not "AI referee":**
- Traveling detection (ball held too long without dribble motion detected)
- Foul/contact detection (bounding-box overlap + velocity spike)
- Shot-make detection (ball descending into a calibrated hoop region)

These three are **the hard, unsolved part of sports CV** even for
well-funded companies with multi-camera rigs. This app treats them
correctly: they land in `FlaggedEvent`/`review` UI as **candidates a human
confirms or rejects**, never as auto-accepted stats. Don't wire these to
count as official box-score truth without a human in the loop — the code
is structured so that's the natural, easy thing to do (see
`app/routers/games.py` — stats vs. flagged_events are separate tables by
design).

**Needs real-world tuning before this is production-grade:**
- The YOLO model here is COCO-pretrained (general "person" + "sports ball"
  classes). Ball detection especially will miss fast, blurred, small balls
  in real gameplay footage. Fine-tuning YOLO on your own labeled basketball
  footage (a few hundred annotated frames goes a long way) is the single
  highest-leverage improvement you can make. Swap the weights via
  `YOLO_MODEL_PATH` in `.env` — no code changes needed elsewhere.
- The tracker is a simplified IOU/centroid matcher, not ByteTrack/DeepSORT.
  It'll hold up fine for a handful of players on one half-court camera;
  it'll struggle with dense clusters near the hoop. `app/cv/tracker.py` is
  isolated specifically so you can swap in a stronger tracker without
  touching detection or stats code.
- Court calibration (hoop regions, 3pt line, out-of-bounds) is manual right
  now (`Game.court_calibration`, a JSON blob of bbox regions) — there's no
  in-app calibration UI yet. That's a good next screen to build: let a
  scorekeeper tap the hoop location once per camera setup before recording.

## Repo layout

```
backcourt/
├── backend/              FastAPI service: API, DB models, CV pipeline
│   ├── app/
│   │   ├── cv/            detector, tracker, identity (jersey OCR), stat engine, pipeline orchestrator
│   │   ├── models/         SQLAlchemy models + Pydantic schemas
│   │   ├── routers/        players, games, live (WebSocket)
│   │   ├── services/       storage (S3/local), clipper (ffmpeg)
│   │   └── main.py
│   ├── requirements.txt
│   └── Dockerfile
├── app/                   Expo (React Native + web) app
│   ├── app/                screens (Expo Router file-based routing)
│   ├── components/         CameraRecorder, TrackingOverlay
│   ├── hooks/               useLiveTracking (WebSocket + frame sampling)
│   └── lib/                 api client, zustand store
└── docker-compose.yml     Postgres + MinIO + backend, one command
```

## Running the backend

```bash
cd backcourt
docker compose up --build
```

This starts Postgres, MinIO (S3-compatible local storage), and the FastAPI
backend on `http://localhost:8000`. Tables are auto-created on startup in
development mode. Check it's alive:

```bash
curl http://localhost:8000/health
```

Without Docker, you need Postgres running locally and:

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # adjust DATABASE_URL if needed
uvicorn app.main:app --reload
```

Note on `easyocr` and `ultralytics`: both download model weights on first
use (a few hundred MB total). Make sure the container/machine has internet
access the first time it runs, or pre-bake the weights into the Docker
image for offline deployment.

## Running the app

```bash
cd app
npm install
npx expo start
```

Then press `i` (iOS simulator), `a` (Android emulator), or `w` (web) — or
scan the QR code with Expo Go on a physical phone. Update
`app.json` → `expo.extra.apiBaseUrl` to point at your backend's real
address when testing on a physical device (localhost won't resolve from a
phone; use your machine's LAN IP).

## Core workflow

1. **Roster** — add players with name + jersey number (jersey number is the
   primary signal used for in-video identification — keep it accurate).
2. **New Game** — pick which registered players are playing, creates a
   `Game` record.
3. **Record** — opens the camera, streams sampled frames to the backend's
   live WebSocket for a real-time tracking overlay, and records full-quality
   video locally at the same time.
4. **Upload** — on stopping, the full recording uploads to the backend,
   which kicks off the full CV pipeline as a background job (detection →
   tracking → jersey OCR → stat/flag inference → clip generation).
5. **Review** — once processing completes, view auto-computed stats, review
   and confirm/reject flagged candidate events (fouls/traveling), and watch
   auto-generated per-player clips.

## Extending this

- **Better ball tracking**: fine-tune YOLO on your own footage; consider a
  smaller, faster model dedicated just to ball detection running at higher
  frame rate alongside a slower player-detection pass.
- **3-point vs 2-point**: currently everything scored defaults to 2 points;
  add a court-space homography (map pixel coords to real court coordinates
  using `Game.court_calibration`) to compute actual shot distance.
- **Multi-camera**: the whole pipeline currently assumes one camera feed.
  Multi-camera fusion (for full-court coverage) is a significant follow-on
  project, not a small tweak.
- **Stronger re-ID**: add an appearance-embedding model (e.g. a small
  ResNet feature extractor) as a second identity signal alongside jersey
  OCR, for frames where the jersey number isn't legible (player facing away,
  motion blur).
