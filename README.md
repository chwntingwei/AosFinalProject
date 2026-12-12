# TaiwanFlow 3D: Decoupled Scooter Navigation & RL Route Optimization

A low-latency, offline-capable 3D navigation and route optimization system built for Taiwan's scooter traffic environment. Designed for the Advanced Operating Systems (AOS) final project, this system decouples heavy global graph initialization from real-time local rerouting, integrating 1,905 Taiwan speed camera locations, real-time traffic awareness, and reinforcement learning (RL) path selection.

## Key Features

- **Decoupled Routing Architecture (`Local Opt` vs. `Global A*`)**: Offloads full-graph parsing into precomputed binary graph caches (`taiwan_full.pkl`, `taipei_graph.pkl`) while executing fast local trajectory re-optimization during live movement.
- **Scooter-Specific & Multi-Mode Routing**: Supports `fastest`, `min_cam` (speed-camera avoidance), and `scooter` routing modes tailored to local road restrictions.
- **Speed Camera & Destination Proximity Alerts**: Non-intrusive 500m speed-camera warnings (`speed_cameras.json`, 1,905 locations) and 1km destination alerts designed not to interrupt background audio playback.
- **3D Visualization & Flying-Car View**: Interactive 3D map rendering with dynamic camera perspectives, TomTom POI search, and en-route / destination parking lookup.
- **Reinforcement Learning & 500-Case Benchmark**: Evaluated across 500 simulated traffic and speed-camera scenarios (`sim_500_results.csv`), achieving a **100% pass rate** and **393s cumulative time saved** compared to baseline routing.

## Project Structure

- `speed_cameras.json` — Dataset of 1,905 speed camera coordinates across Taiwan
- `dream_mall_nye_sim.py` — End-to-end simulation script (Xiziwan to Kaohsiung Dream Mall)
- `sim_500_results.csv` — Benchmark evaluation logs across 500 test cases
- Core routing engine, 3D frontend/backend modules, and RL policy scripts

*(Note: Large offline OpenStreetMap graph caches `taiwan_full.pkl`, `taipei_graph.pkl`, and raw `taiwan-latest.osm.pbf` are excluded from version control due to GitHub file size limits.)*

## Setup & Installation

1. **Clone the repository**

        git clone [https://github.com/chwntingwei/AosFinalProject.git](https://github.com/chwntingwei/AosFinalProject.git)
        cd AosFinalProject

2. **Install dependencies**

        pip install osmnx networkx numpy pandas flask flask-socketio torch

3. **Prepare offline map caches**

   Place the pre-built graph files (`taiwan_full.pkl`, `taipei_graph.pkl`) or raw OSM extract (`taiwan-latest.osm.pbf`) into the project root directory before launching the backend server.

## Usage

Run the Kaohsiung route simulation (Xiziwan to Dream Mall) with live rerouting and speed-camera alerts:

    python dream_mall_nye_sim.py

## Benchmark Summary (500 Simulated Scenarios)

- **Pass Rate**: 100% across `fastest`, `min_cam`, and `scooter` routing modes
- **Efficiency Gain**: 393 seconds saved over standard global static routing under dynamic traffic and camera constraints
