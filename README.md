# Iggy Hand Converter

Real-time Ignition Casino hand history grabber for macOS with PokerTracker 4 HUD support.

PokerTracker 4's Ignition Hand Grabber is Windows-only. This tool fills the gap on macOS by capturing the Ignition table window in real time, extracting game state via screen capture and image analysis, and writing PokerStars-format hand histories that PT4 can auto-import for a live HUD.

## Supported Games

- NL Hold'em cash (6-max, 9-max, heads-up)
- Zone Poker (fast-fold) cash

## Requirements

- macOS 13+ (Ventura or later)
- Python 3.11+
- Ignition Casino desktop client (browser play is not supported)
- PokerTracker 4 for macOS

## Installation

```bash
cd iggy-hand-converter
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e .
```

## macOS Permissions

The app requires **Screen Recording** permission. When you first run it, macOS will prompt you to grant access. You can also add it manually:

**System Preferences > Privacy & Security > Screen Recording** — enable your terminal app (Terminal.app, iTerm2, etc.) or the Python binary.

## Quick Start

1. **Configure** — edit `config.toml`:
   ```toml
   [paths]
   output_dir = "~/poker/hand_histories"

   [capture]
   table_size = "6max"

   [player]
   hero_name = "Hero"
   ```

2. **Start PokerTracker 4** and configure it to auto-import from your `output_dir`:
   - Go to **Configure > Sites & Import Options > PokerStars**
   - Add the output directory as a hand history folder

3. **Open an Ignition table** and start the converter:
   ```bash
   iggy
   # or
   python -m iggy.main
   ```

4. The HUD will appear on your Ignition tables once PT4 imports the first hands.

## Usage

```
iggy [options]

Options:
  -c, --config PATH       Path to config.toml
  -o, --output-dir PATH   Override output directory
  --table-size {6max,9max,hu}  Override table size
  --debug-screenshots     Save captured frames for debugging
  --calibrate             Run calibration mode
```

## Calibration

If the default region mappings don't align with your Ignition client (different resolution, scaling, or client version), run calibration mode:

```bash
iggy --calibrate
```

This captures a screenshot of your table and overlays the region-of-interest rectangles. Inspect the output image (`calibration_overlay.png`) and adjust coordinates in `src/iggy/vision/table_regions.py` as needed.

## Card Templates

For best card recognition accuracy, capture template images from your Ignition client:

1. Take a screenshot of each card visible on the table
2. Crop to just the card image
3. Save as `<rank><suit>.png` (e.g., `As.png`, `Kh.png`, `2c.png`) in `src/iggy/vision/templates/`
4. Also capture a card back image as `back.png`

Without templates, the system falls back to colour-based heuristics which are less reliable.

## How It Works

```
Ignition Client → Screen Capture (Quartz) → Image Analysis (Vision + OpenCV)
    → Hand State Machine → PokerStars Format Writer → Output Dir → PT4 HUD
```

1. **Window Detection**: finds Ignition table windows via `CGWindowListCopyWindowInfo`
2. **Screen Capture**: captures window contents via `CGWindowListCreateImage` (~2-3 fps)
3. **Card Recognition**: identifies cards via OpenCV template matching
4. **Text OCR**: reads chip stacks, pot, and bet amounts via Apple Vision framework
5. **State Machine**: tracks hand progression (preflop → flop → turn → river → showdown)
6. **Format Writer**: serializes completed hands to PokerStars text format
7. **File Manager**: appends to daily hand history files in the output directory

## Running Tests

```bash
pip install pytest
pytest tests/ -v
```

## Limitations

- **Zone Poker HUD**: since players rotate every hand, HUD stats are per-session only (your own stats accumulate normally)
- **Card templates required**: without template images captured from your specific Ignition client, card recognition relies on heuristics
- **Region calibration**: the default ROI coordinates are approximate and may need adjustment for your resolution and display scaling
- **Anonymous tables**: Ignition uses anonymous player names; opponents are labelled Player1-Player6 by seat position

## License

MIT
