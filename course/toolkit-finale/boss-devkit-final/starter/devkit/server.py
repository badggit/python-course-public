from mcp.server.mcpserver import MCPServer

server = MCPServer("devkit")

# Declare the tools log_levels, service_summary, top_services and repo_summary here.


def main() -> None:
    """Run the devkit MCP server on stdio."""
    raise NotImplementedError


if __name__ == "__main__":
    server.run()
