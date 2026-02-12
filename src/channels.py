"""Multi-channel router with heartbeat monitoring and failover."""

import json
import time
import logging
from typing import Any, Dict, List
from src.browser_engine import NativeBrowser

logger = logging.getLogger(__name__)


class ChannelRouter:
    """Route browser actions through multiple channels with failover."""

    def __init__(self, config_path: str = "channels.json", debug: bool = False):
        """
        Initialize channel router.

        Args:
            config_path: Path to channels.json config
            debug: Enable debug logging
        """
        self.debug = debug
        self.config = self._load_config(config_path)
        self.channels = self.config.get("channels", ["direct", "api", "mcp", "cli"])
        self.heartbeat_interval = self.config.get("heartbeat_interval_seconds", 5)
        self.channel_timeout = self.config.get("channel_timeout_seconds", 2)
        self.api_port = self.config.get("api_port", 8080)

        # Initialize channel health status
        self.heartbeats: Dict[str, Dict[str, Any]] = {
            ch: {"last": time.time(), "healthy": True} for ch in self.channels
        }

        # Initialize browser (direct channel)
        self.browser = NativeBrowser(debug=debug)
        logger.info(f"ChannelRouter initialized with channels: {self.channels}")

        # Start API server in background
        self._start_api_server()

    def _load_config(self, config_path: str) -> dict:
        """Load configuration from JSON."""
        try:
            with open(config_path, 'r') as f:
                config = json.load(f)
                logger.info(f"Config loaded from {config_path}")
                return config
        except FileNotFoundError:
            logger.warning(f"Config not found at {config_path}, using defaults")
            return {}

    def _start_api_server(self):
        """Start API server in background thread."""
        try:
            from src.api_server import start_api_server
            start_api_server(self.browser, port=self.api_port)
            logger.info(f"API server started on localhost:{self.api_port}")
        except Exception as e:
            logger.error(f"Failed to start API server: {e}")

    def _check_heartbeat(self, channel: str) -> bool:
        """Check if channel is healthy."""
        now = time.time()
        last = self.heartbeats[channel]["last"]

        # Simple health check: ping channel every N seconds
        if now - last > self.heartbeat_interval:
            try:
                if channel == "direct":
                    # Check if window is alive
                    is_alive = self.browser.is_alive()
                elif channel == "api":
                    # Ping API port
                    import requests
                    requests.get(f"http://localhost:{self.api_port}/health", timeout=1)
                    is_alive = True
                elif channel == "mcp":
                    # Assume MCP is healthy (ZeroMQ doesn't have built-in health checks)
                    is_alive = True
                elif channel == "cli":
                    # CLI is always available if subprocess works
                    is_alive = True
                else:
                    is_alive = False

                self.heartbeats[channel]["healthy"] = is_alive
                self.heartbeats[channel]["last"] = now
                logger.debug(f"Heartbeat check for {channel}: {'OK' if is_alive else 'FAIL'}")
                return is_alive
            except Exception as e:
                logger.warning(f"Heartbeat check failed for {channel}: {e}")
                self.heartbeats[channel]["healthy"] = False
                return False

        return self.heartbeats[channel]["healthy"]

    def execute(self, action: str, args: List[Any] = None, kwargs: Dict[str, Any] = None) -> Any:
        """
        Execute action through available channels with failover.

        Args:
            action: Method name (e.g., 'load_url', 'execute_js')
            args: Positional arguments
            kwargs: Keyword arguments

        Returns:
            Result from successful channel
        """
        if args is None:
            args = []
        if kwargs is None:
            kwargs = {}

        logger.info(f"Executing {action} with {len(args)} args")

        # Check heartbeats and try channels in order
        for attempt in range(3):  # 3 retry attempts
            for channel in self.channels:
                if not self._check_heartbeat(channel):
                    logger.debug(f"Skipping unhealthy channel: {channel}")
                    continue

                try:
                    logger.debug(f"Trying {channel} channel for {action}")
                    result = self._execute_on_channel(channel, action, args, kwargs)
                    logger.info(f"✓ {action} succeeded on {channel}")
                    return result
                except Exception as e:
                    logger.warning(f"✗ {action} failed on {channel}: {e}")
                    self.heartbeats[channel]["healthy"] = False

            # Wait before retry
            if attempt < 2:
                time.sleep(0.5)

        raise RuntimeError(f"All channels failed for {action}")

    def _execute_on_channel(self, channel: str, action: str, args: List[Any], kwargs: Dict[str, Any]) -> Any:
        """Execute on specific channel."""
        if channel == "direct":
            # Direct in-process call
            method = getattr(self.browser, action)
            return method(*args, **kwargs)

        elif channel == "api":
            # HTTP API call
            import requests
            url = f"http://localhost:{self.api_port}/api/{action}"
            resp = requests.post(
                url,
                json={"args": args, "kwargs": kwargs},
                timeout=self.channel_timeout
            )
            resp.raise_for_status()
            return resp.json().get("result")

        elif channel == "mcp":
            # MCP/ZeroMQ call
            from src.mcp_handler import mcp_call
            return mcp_call(action, args, kwargs)

        elif channel == "cli":
            # CLI subprocess call
            from src.cli_wrapper import cli_call
            return cli_call(action, args, kwargs)

        else:
            raise ValueError(f"Unknown channel: {channel}")

    def close(self):
        """Close router and resources."""
        try:
            self.browser.close()
            logger.info("ChannelRouter closed")
        except Exception as e:
            logger.error(f"Error closing router: {e}")
