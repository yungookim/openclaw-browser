"""MCP (Message Control Protocol) handler for ZeroMQ-based communication."""

import json
import logging
from typing import Any, List, Dict

logger = logging.getLogger(__name__)

# Try to import ZeroMQ; fallback to mock if not available
try:
    import zmq
    HAS_ZMQ = True
except ImportError:
    logger.warning("ZeroMQ not available; MCP channel will be mocked")
    HAS_ZMQ = False


class MCPHandler:
    """Handle MCP communication via ZeroMQ."""

    def __init__(self, port: int = 5555):
        self.port = port
        self.context = None
        self.socket = None
        self._init_zmq()

    def _init_zmq(self):
        """Initialize ZeroMQ context and socket."""
        if not HAS_ZMQ:
            logger.warning("ZeroMQ not initialized (not installed)")
            return

        try:
            self.context = zmq.Context()
            self.socket = self.context.socket(zmq.PUB)
            self.socket.bind(f"tcp://*:{self.port}")
            logger.info(f"MCP publisher bound to tcp://*:{self.port}")
        except Exception as e:
            logger.error(f"Failed to initialize ZeroMQ: {e}")

    def publish(self, action: str, args: List[Any], kwargs: Dict[str, Any]) -> str:
        """Publish action to MCP subscribers."""
        if not self.socket:
            logger.warning("MCP socket not initialized; returning mock response")
            return "mock_mcp_response"

        try:
            message = json.dumps({
                "action": action,
                "args": args,
                "kwargs": kwargs
            })
            self.socket.send_string(f"browser:{message}")
            logger.info(f"MCP published: {action}")
            return f"mcp_sent:{action}"
        except Exception as e:
            logger.error(f"MCP publish failed: {e}")
            raise

    def close(self):
        """Close MCP socket and context."""
        if self.socket:
            self.socket.close()
        if self.context:
            self.context.term()
        logger.info("MCP handler closed")


# Global MCP handler instance
_mcp_handler = None


def init_mcp(port: int = 5555) -> MCPHandler:
    """Initialize global MCP handler."""
    global _mcp_handler
    _mcp_handler = MCPHandler(port=port)
    return _mcp_handler


def mcp_call(action: str, args: List[Any], kwargs: Dict[str, Any]) -> Any:
    """Call browser action via MCP."""
    if not _mcp_handler:
        init_mcp()

    try:
        result = _mcp_handler.publish(action, args, kwargs)
        logger.debug(f"MCP call succeeded: {action} → {result}")
        return result
    except Exception as e:
        logger.error(f"MCP call failed: {action} → {e}")
        raise
