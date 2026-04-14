"""CLI entry point and main capture loop."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import time
from pathlib import Path

from iggy.config import Config
from iggy.capture.window import IgnitionWindowFinder
from iggy.capture.screenshot import ScreenCapture
from iggy.vision.card_reader import CardReader
from iggy.vision.text_reader import TextReader
from iggy.vision.table_regions import get_table_regions
from iggy.hand.state_machine import HandStateMachine
from iggy.writer.file_manager import FileManager

logger = logging.getLogger("iggy")

_shutdown = False


def _handle_signal(signum: int, _frame: object) -> None:
    global _shutdown
    logger.info("Received signal %d, shutting down...", signum)
    _shutdown = True


def setup_logging(level: str) -> None:
    numeric = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(
        level=numeric,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="iggy",
        description="Real-time Ignition Casino hand grabber for macOS",
    )
    parser.add_argument(
        "-c", "--config",
        type=Path,
        default=None,
        help="Path to config.toml",
    )
    parser.add_argument(
        "-o", "--output-dir",
        type=Path,
        default=None,
        help="Override output directory for hand histories",
    )
    parser.add_argument(
        "--table-size",
        choices=["6max", "9max", "hu"],
        default=None,
        help="Override table size",
    )
    parser.add_argument(
        "--debug-screenshots",
        action="store_true",
        default=False,
        help="Save captured screenshots for debugging",
    )
    parser.add_argument(
        "--calibrate",
        action="store_true",
        default=False,
        help="Run calibration mode to map table regions",
    )
    return parser.parse_args()


def run_calibration(config: Config) -> None:
    """Interactive calibration mode for mapping table regions."""
    from iggy.vision.calibration import run_calibration_wizard
    run_calibration_wizard(config)


def run_capture_loop(config: Config) -> None:
    """Main capture loop: find windows, screenshot, analyse, write hands."""
    finder = IgnitionWindowFinder()
    capture = ScreenCapture()
    card_reader = CardReader()
    text_reader = TextReader()
    regions = get_table_regions(config.capture.table_size)
    file_mgr = FileManager(config.paths.output_dir)

    table_machines: dict[int, HandStateMachine] = {}

    poll_sec = config.capture.poll_interval_ms / 1000.0
    logger.info("Starting capture loop (poll every %dms)", config.capture.poll_interval_ms)
    logger.info("Output directory: %s", config.paths.output_dir)

    while not _shutdown:
        windows = finder.find_tables()

        if not windows:
            time.sleep(1.0)
            continue

        for win_id, win_info in windows.items():
            image = capture.capture_window(win_id)
            if image is None:
                continue

            if config.debug.save_screenshots:
                capture.save_debug_screenshot(image, win_id)

            if win_id not in table_machines:
                table_machines[win_id] = HandStateMachine(
                    table_id=win_id,
                    table_name=win_info.get("name", f"Table-{win_id}"),
                    hero_name=config.player.hero_name,
                    table_size=config.capture.table_size,
                    regions=regions,
                    card_reader=card_reader,
                    text_reader=text_reader,
                    file_manager=file_mgr,
                )

            machine = table_machines[win_id]
            machine.process_frame(image)

        stale = [wid for wid in table_machines if wid not in windows]
        for wid in stale:
            logger.info("Table window %d closed, removing tracker", wid)
            del table_machines[wid]

        time.sleep(poll_sec)

    logger.info("Capture loop stopped")


def main() -> None:
    args = parse_args()
    config = Config.load(args.config)

    if args.output_dir:
        config.paths.output_dir = args.output_dir.expanduser()
    if args.table_size:
        config.capture.table_size = args.table_size
    if args.debug_screenshots:
        config.debug.save_screenshots = True

    setup_logging(config.debug.log_level)

    config.paths.output_dir.mkdir(parents=True, exist_ok=True)

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    logger.info("Iggy Hand Converter v0.1.0")

    if args.calibrate:
        run_calibration(config)
    else:
        run_capture_loop(config)


if __name__ == "__main__":
    main()
