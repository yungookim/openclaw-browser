"""CLI wrapper for subprocess-based browser control."""

import sys
import json
import logging
import argparse
import subprocess
from typing import Any, List, Dict

logger = logging.getLogger(__name__)


def cli_call(action: str, args: List[Any], kwargs: Dict[str, Any]) -> str:
    """Call browser action via subprocess CLI."""
    try:
        # Build command
        cmd = ["python", "-m", "src.cli_wrapper", action] + [json.dumps(arg) for arg in args]
        
        # Add kwargs
        for key, value in kwargs.items():
            cmd.extend([f"--{key}", json.dumps(value)])

        logger.debug(f"CLI subprocess: {' '.join(cmd)}")

        # Execute
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)

        if result.returncode == 0:
            logger.info(f"CLI call succeeded: {action}")
            return result.stdout.strip()
        else:
            logger.error(f"CLI call failed: {result.stderr}")
            raise RuntimeError(f"CLI error: {result.stderr}")

    except subprocess.TimeoutExpired:
        logger.error(f"CLI call timeout: {action}")
        raise RuntimeError(f"CLI timeout for {action}")
    except Exception as e:
        logger.error(f"CLI call exception: {e}")
        raise


def main():
    """CLI entry point for native-browser command."""
    parser = argparse.ArgumentParser(description="OpenClaw Native Browser CLI")
    parser.add_argument("action", help="Browser action (load, execute_js, get_dom)")
    parser.add_argument("args", nargs="*", help="Action arguments (JSON-encoded)")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()

    # Setup logging
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )

    try:
        from src.browser_engine import NativeBrowser
        browser = NativeBrowser(debug=args.debug)

        # Parse JSON arguments
        parsed_args = []
        for arg in args.args:
            try:
                parsed_args.append(json.loads(arg))
            except json.JSONDecodeError:
                parsed_args.append(arg)

        # Call method
        method = getattr(browser, args.action, None)
        if not method:
            raise AttributeError(f"Unknown action: {args.action}")

        result = method(*parsed_args)
        print(json.dumps(result) if result is not None else "")

    except Exception as e:
        logger.error(f"CLI error: {e}")
        sys.stderr.write(f"Error: {e}\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
