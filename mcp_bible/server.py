"""
Bible MCP Server

This demonstrates how to create a complete MCP server by extending
BaseMCPServer from mcp-service-kit.

Run it with:
    mcp-bible --mode stdio
    mcp-bible --mode http --port 3000 --no-auth
"""

import logging

from mcp_service_kit import BaseMCPServer, create_main_with_modes

from mcp_bible import __version__
from mcp_bible.bible_service import BibleService
from mcp_bible.config import AppConfig
from mcp_bible.service import BibleMCPService

logger = logging.getLogger(__name__)


class BibleMCPServer(BaseMCPServer):
    """
    Bible MCP Server implementation

    Extends BaseMCPServer to provide Bible functionality via MCP protocol.
    Only the service metadata is required; override create_auth_provider()
    to protect the HTTP transport.
    """

    @property
    def service_title(self) -> str:
        """Human-readable server title"""
        return "Bible MCP Server"

    @property
    def service_description(self) -> str:
        """Server description"""
        return (
            "Provides Bible passage retrieval capabilities via Model Context Protocol (MCP). "
            "Supports multiple Bible translations with automatic parsing and cleaning. "
            "Built using mcp-service-kit."
        )

    @property
    def service_version(self) -> str:
        """Service version"""
        return __version__

    def bootstrap_instructions(self) -> str:
        """
        Short guidance sent on initialization (dynamic discovery mode)

        Overrides the kit's generic text with server-specific steps so clients
        that never call get_instructions still know to search before calling.
        """
        return (
            "Bible passage retrieval over MCP. Tools are hidden until searched.\n\n"
            "1. Call search_tools with the task (e.g. \"read a Bible passage\") "
            "to find get_passage.\n"
            "2. Call get_passage via call_tool with a passage reference "
            "(e.g. \"John 3:16\") and an optional version "
            "(default ESV; any BibleGateway abbreviation)."
        )


def create_bible_service(config: AppConfig) -> BibleMCPService:
    """Factory function for creating the Bible service"""
    # Create bible service (business logic)
    bible_service = BibleService(api_config=config.bible_api)

    # Create MCP service wrapper
    return BibleMCPService(bible_service)


main = create_main_with_modes(
    BibleMCPServer,
    create_bible_service,
    AppConfig,
    "mcp-bible",
    "Bible MCP Server - Provides Bible passage retrieval via MCP protocol"
)


if __name__ == "__main__":
    main()
