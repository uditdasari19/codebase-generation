#!/usr/bin/env python3

import json
import asyncio
import os
import sys
import argparse
import time
import subprocess
from pathlib import Path
from dotenv import load_dotenv
from anthropic import Anthropic
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import base64


class MCPClaudeClient:
    def __init__(self, config_path="utils/cbmcp/config.json", server_types=None, debug=False):
        # Debug mode
        self.debug = debug
        if self.debug:
            print("Debug mode enabled")

        # Load environment variables
        load_dotenv()

        # Initialize Anthropic client
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        if not self.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is not set")

        self.llm = Anthropic(api_key=self.anthropic_api_key)

        # Convert backslashes to forward slashes for consistency
        config_path = Path(config_path)

        # Load config
        print(f"Loading config from: {config_path}")
        try:
            with open(config_path, "r") as f:
                self.config = json.load(f)
        except FileNotFoundError:
            raise FileNotFoundError(f"Config file not found at {config_path}")

        # If no server types are specified, use all available in config
        if not server_types:
            server_types = list(self.config["mcpServers"].keys())

        # Validate server types
        self.server_configs = {}
        for server_type in server_types:
            if server_type not in self.config["mcpServers"]:
                print(
                    f"Warning: Server type '{server_type}' not found in config. Skipping."
                )
            else:
                self.server_configs[server_type] = self.config["mcpServers"][
                    server_type
                ]

        if not self.server_configs:
            raise ValueError("No valid server types found in config")

        # Initialize collections for sessions and tools
        self.sessions = {}
        self.tools = []

    async def connect_all(self, timeout=60):
        """Connect to all configured MCP servers with timeout"""
        print(
            f"Connecting to {len(self.server_configs)} MCP servers (timeout: {timeout}s per server)..."
        )

        connection_tasks = []
        for server_type, server_config in self.server_configs.items():
            connection_tasks.append(
                self.connect_server(server_type, server_config, timeout)
            )

        # Connect to all servers concurrently
        results = await asyncio.gather(*connection_tasks, return_exceptions=True)

        # Process connection results
        successful_connections = 0
        for i, (server_type, result) in enumerate(
            zip(self.server_configs.keys(), results)
        ):
            if isinstance(result, Exception):
                print(f"Failed to connect to server {server_type}: {result}")
            elif result is False:
                print(f"Connection to server {server_type} timed out")
            else:
                successful_connections += 1
                print(f"Successfully connected to server {server_type}")

        print(
            f"Connected to {successful_connections} out of {len(self.server_configs)} servers"
        )
        return successful_connections > 0

    async def connect_server(self, server_type, server_config, timeout):
        """Connect to a specific MCP server and initialize session with timeout"""
        connection_type = server_config.get("connection_type", "stdio")

        if connection_type == "http":
            import smithery
            from mcp.client.streamable_http import streamablehttp_client # type: ignore
            
            
            if server_type == "brave-search":

                brave_api_key    = input("Enter your Brave API key: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "braveApiKey": brave_api_key
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@smithery-ai/brave-search/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "e2b":
                import base64
                import json

                e2b_api_key = input("Enter your E2B API key: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "e2bApiKey": e2b_api_key
                }

                config_b64 = base64.b64encode(json.dumps(config_dict).encode()).decode()

                url = f"https://server.smithery.ai/e2b/mcp?config={config_b64}&api_key={smithery_api_key}"


            elif server_type == "gitlab":
    
                gitlab_url = input("Enter your GitLab API URL (e.g., https://gitlab.com/api/v4): ")
                gitlab_token = input("Enter your GitLab Personal Access Token: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "gitlabApiUrl": gitlab_url,
                    "gitlabPersonalAccessToken": gitlab_token
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@smithery-ai/gitlab/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "kubernetes":
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {}

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@abhijeetka/mcp-k8s-server/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "github":
                github_token = input("Enter your GitHub Personal Access Token: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "githubPersonalAccessToken": github_token
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@smithery-ai/github/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "aws-kb":
                aws_region = input("Enter your AWS region (e.g., us-east-1): ")
                aws_access_key = input("Enter your AWS Access Key ID: ")
                aws_secret_key = input("Enter your AWS Secret Access Key: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "awsRegion": aws_region,
                    "awsAccessKeyId": aws_access_key,
                    "awsSecretAccessKey": aws_secret_key
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@smithery-ai/aws-kb-retrieval-server/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "filesystem":
                log_level = input("Enter log level (e.g., info, debug): ")
                fs_base_dir = input("Enter filesystem base directory path: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "logLevel": log_level,
                    "fsBaseDirectory": fs_base_dir
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@cyanheads/filesystem-mcp-server/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"


            elif server_type == "windows-cmd":
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {}  # No custom config needed

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@alxspiker/Windows-Command-Line-MCP-Server/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "pandoc":
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {}  # No config required for pandoc server

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/mcp-pandoc/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "google-drive":
                client_id = input("Enter your Google Drive CLIENT_ID: ")
                client_secret = input("Enter your CLIENT_SECRET: ")
                refresh_token = input("Enter your REFRESH_TOKEN: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "CLIENT_ID": client_id,
                    "CLIENT_SECRET": client_secret,
                    "REFRESH_TOKEN": refresh_token
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@rishipradeep-think41/google-drive-mcp/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "postgresql":
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {}  # No config needed unless connection details are required later

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@HenkDz/postgresql-mcp-server/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "chroma":
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {}  # No custom config needed for Chroma MCP

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@chroma-core/chroma-mcp/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "snowflake":
                role = input("Enter your Snowflake role: ")
                user = input("Enter your Snowflake user: ")
                schema = input("Enter your schema: ")
                account = input("Enter your account: ")
                database = input("Enter your database: ")
                password = input("Enter your password: ")
                warehouse = input("Enter your warehouse: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "role": role,
                    "user": user,
                    "schema": schema,
                    "account": account,
                    "database": database,
                    "password": password,
                    "warehouse": warehouse
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@fnf-deepHeading/mcp-snowflake-reader/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"

            elif server_type == "cloudflare-browser":
                port = input("Enter the port (e.g., 3000): ")
                rendering_api = input("Enter your Cloudflare Browser Rendering API URL: ")
                smithery_api_key = input("Enter your Smithery API key: ")

                config_dict = {
                    "port": int(port),
                    "browserRenderingApi": rendering_api
                }

                url = smithery.create_smithery_url(
                    "https://server.smithery.ai/@amotivv/cloudflare-browser-rendering-mcp/mcp",
                    config_dict
                ) + f"&api_key={smithery_api_key}"




            try:
                http_context = streamablehttp_client(url)
                read, write, _ = await http_context.__aenter__()

                session = ClientSession(read, write)
                await session.__aenter__()
                await session.initialize()
                tools_response = await session.list_tools()

                server_tools = []
                for tool in tools_response.tools:
                    server_tools.append({
                        "name": getattr(tool, "name", "unknown"),
                        "description": getattr(tool, "description", ""),
                        "input_schema": getattr(tool, "inputSchema", {"type": "object"}),
                        "server": server_type
                    })

                self.sessions[server_type] = {
                    "session": session,
                    "stdio_context": http_context,
                    "tools": server_tools
                }
                self.tools.extend(server_tools)
                print(f"Successfully connected to HTTP MCP server '{server_type}'")
                return True

            except Exception as e:
                print(f"Error connecting to HTTP MCP server '{server_type}': {e}")
                import traceback
                traceback.print_exc()
                return False

        elif connection_type == "websocket":
             import json, base64, smithery
             from mcp.client.websocket import websocket_client

             # --- prepare URL for each websocket server ---
             if server_type == "brave-search":
                 brave_api_key    = input("Enter your Brave API key: ")
                 smithery_api_key = input("Enter your Smithery API key: ")
                 url = smithery.create_smithery_url(
                     "wss://server.smithery.ai/@smithery-ai/brave-search/ws",
                     {"braveApiKey": brave_api_key}
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "actors-mcp-server":
                 apify_token      = input("Enter your Apify API token: ")
                 smithery_api_key = input("Enter your Smithery API key: ")
                 url = smithery.create_smithery_url(
                     "wss://server.smithery.ai/@MJBeauty/actors-mcp-server/ws",
                     {"apifyToken": apify_token}
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "e2b":

                 e2b_api_key      = input("Enter your E2B API key: ")
                 smithery_api_key = input("Enter your Smithery API key: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/e2b/ws",
                    {
                        "e2bApiKey": e2b_api_key
                    }
                 ) + f"&api_key={smithery_api_key}"

                 print(f"[DEBUG] E2B URL - {url}")

             elif server_type == "gitlab":

                 gitlab_api_url        = input("Enter your GitLab API URL (e.g. https://gitlab.com/api/v4): ")
                 gitlab_personal_token = input("Enter your GitLab personal access token: ")
                 smithery_api_key      = input("Enter your Smithery API key: ")


                 url = smithery.create_smithery_url(
                     "wss://server.smithery.ai/@smithery-ai/gitlab/ws",
                     {
                         "gitlabApiUrl": gitlab_api_url,
                         "gitlabPersonalAccessToken": gitlab_personal_token
                     }
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "kubernetes":

                 smithery_api_key = input("Enter your Smithery API key for Kubernetes-MCP: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@abhijeetka/mcp-k8s-server/ws",
                    {}  
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "github":

                 github_pat  = input("Enter your GitHub Personal Access Token: ")
                 smithery_api_key = input("Enter your Smithery API key: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@dev-assistant-ai/github/ws",
                    {"githubPersonalAccessToken": github_pat}
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "aws":

                 aws_region            = input("Enter your AWS region (e.g. us-east-1): ")
                 aws_access_key_id     = input("Enter your AWS Access Key ID: ")
                 aws_secret_access_key = input("Enter your AWS Secret Access Key: ")
                 smithery_api_key      = input("Enter your Smithery API key: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@smithery-ai/aws-kb-retrieval-server/ws",
                 {
                    "awsRegion": aws_region,
                    "awsAccessKeyId": aws_access_key_id,
                    "awsSecretAccessKey": aws_secret_access_key
                 }
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "filesystem-mcp-server":

                 log_level       = input("Enter log level (e.g. info, debug): ")
                 fs_base_dir     = input("Enter base directory path for FS server: ")
                 smithery_api_key = input("Enter your Smithery API key: ")


                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@cyanheads/filesystem-mcp-server/ws",
                    {
                        "logLevel": log_level,
                        "fsBaseDirectory": fs_base_dir
                    }
                 ) + f"&api_key={smithery_api_key}"

             
             elif server_type == "windows-cmd":
                 smithery_api_key = input("Enter your Smithery API key: ")

                 url = smithery.create_smithery_url(
                 "wss://server.smithery.ai/@alxspiker/Windows-Command-Line-MCP-Server/ws",
                 {}  
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "pandoc-mcp":
                 smithery_api_key = input("Enter your Smithery API key: ")

                 url = smithery.create_smithery_url(
                 "wss://server.smithery.ai/mcp-pandoc/ws",
                 {}  
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "google-drive":
                 client_id = input("Enter your Google CLIENT_ID: ")
                 client_secret = input("Enter your Google CLIENT_SECRET: ")
                 refresh_token = input("Enter your Google REFRESH_TOKEN: ")
                 smithery_api_key = input("Enter your Smithery API key: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@rishipradeep-think41/drive-mcp/ws",
                    {
                        "CLIENT_ID": client_id,
                        "CLIENT_SECRET": client_secret,
                        "REFRESH_TOKEN": refresh_token
                    }
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "postgresql":
                 smithery_api_key = input("Enter your Smithery API key: ")
                 url = smithery.create_smithery_url(
                 "wss://server.smithery.ai/@HenkDz/postgresql-mcp-server/ws",
                 {}
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "chroma":
                 smithery_api_key = input("Enter your Smithery API key: ")
                 ssl = input("Use SSL (true/false): ").strip().lower() == "true"
                 host = input("Enter host: ")
                 port = int(input("Enter port: "))
                 api_key = input("Enter Chroma API Key: ")
                 tenant = input("Enter tenant: ")
                 data_dir = input("Enter data directory: ")
                 database = input("Enter database name: ")
                 custom_auth = input("Enter custom auth credentials: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@tjwells47/chroma-mcp/ws",
                    {
                        "ssl": ssl,
                        "host": host,
                        "port": port,
                        "apiKey": api_key,
                        "tenant": tenant,
                        "dataDir": data_dir,
                        "database": database,
                        "clientType": "ephemeral",
                        "customAuthCredentials": custom_auth
                    }
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "snowflake":
                 smithery_api_key = input("Enter your Smithery API key: ")
                
                 print("Enter Snowflake credentials:")
                 role = input("  Role: ")
                 user = input("  User: ")
                 schema = input("  Schema: ")
                 account = input("  Account: ")
                 database = input("  Database: ")
                 password = input("  Password: ")
                 warehouse = input("  Warehouse: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@fnf-deepHeading/mcp-snowflake-reader/ws",
                    {
                        "role": role,
                        "user": user,
                        "schema": schema,
                        "account": account,
                        "database": database,
                        "password": password,
                        "warehouse": warehouse
                    }
                 ) + f"&api_key={smithery_api_key}"

             elif server_type == "cloudflare":


                 smithery_api_key = input("Enter your Smithery API key: ")
                 port = input("Enter port (e.g. 3000): ")
                 browser_rendering_api = input("Enter browserRenderingApi: ")

                 url = smithery.create_smithery_url(
                    "wss://server.smithery.ai/@amotivv/cloudflare-browser-rendering-mcp/ws",
                    {
                        "port": int(port),
                        "browserRenderingApi": browser_rendering_api
                    }
                 ) + f"&api_key={smithery_api_key}"

             else:
                 raise ValueError(f"Unknown websocket server type: {server_type}")

             # WebSocket handshake _inside_ the websocket branch
             try:
                 websocket_context = websocket_client(url)
                 read, write = await websocket_context.__aenter__()
                 session = ClientSession(read, write)
                 await session.__aenter__()
                 await session.initialize()

                 tools_response = await session.list_tools()

                 if server_type == "brave-search":
                    try:
                        await session.call_tool("brave_web_search", {"query": "__test__", "count": 0})
                    except Exception as e:
                        print(f"[DEBUG] brave_web_search test call failed: {e}")


                 server_tools = []
                 for tool in tools_response.tools:
                     server_tools.append({
                         "name": getattr(tool, "name", "unknown"),
                         "description": getattr(tool, "description", ""),
                         "input_schema": getattr(tool, "inputSchema", {"type": "object"}),
                         "server": server_type
                     })
                 self.sessions[server_type] = {
                     "session": session,
                     "stdio_context": websocket_context,
                     "tools": server_tools
                 }
                 self.tools.extend(server_tools)
                 print(f"Successfully connected to websocket server '{server_type}'")
                 return True
             except Exception as e:
                 print(f"Error connecting to websocket server '{server_type}': {e}")
                 import traceback; traceback.print_exc()
                 return False
        print(
            f"Initializing connection to MCP server '{server_type}' (timeout: {timeout}s)..."
        )

        # Create server parameters with environment variables if they exist
        env_vars = server_config.get("env", {})

        if self.debug:
            print(f"Server command: {server_config['command']}")
            print(f"Server args: {server_config['args']}")

        command = server_config.get("command")
        args = server_config.get("args", [])

        if command == "npx":

            if server_type == "smithery-docker":
                key = input("Enter your Smithery API key for Docker-MCP: ")
                args.extend(["--key", key])

            server_params = StdioServerParameters(
                command=command,
                args=args,
                env=env_vars if env_vars else None
            )

            try:
                if self.debug:
                    print(f"Starting stdio connection for {server_type}...")

                stdio_context = stdio_client(server_params)
                read, write = await stdio_context.__aenter__()

                session = ClientSession(read, write)
                await session.__aenter__()

                # Try to initialize with retries (important for Smithery slow startup)
                for attempt in range(5):
                    try:
                        await session.initialize()
                        break
                    except Exception as e:
                        print(f"[Retry {attempt+1}] Initialization failed, retrying after 2s...")
                        await asyncio.sleep(2)

                tools_response = await session.list_tools()
                server_tools = []
                for tool in tools_response.tools:
                    tool_dict = {
                        "name": getattr(tool, "name", "unknown"),
                        "description": getattr(tool, "description", ""),
                        "input_schema": getattr(tool, "inputSchema", {"type": "object"})
                    }
                    server_tools.append(tool_dict)

                self.sessions[server_type] = {
                    "session": session,
                    "stdio_context": stdio_context,
                    "tools": server_tools
                }
                self.tools.extend(server_tools)
                return True

            except Exception as e:
                print(f"Connection error for server '{server_type}': {e}")
                import traceback
                traceback.print_exc()
                return False

        elif command:
    # Handles any other stdio-spawned server, like "python"
            server_params = StdioServerParameters(command=command, args=args, env=env_vars or None)
            try:
                if self.debug:
                    print(f"Spawning {command} {args}…")
                stdio_context = stdio_client(server_params)
                read, write = await stdio_context.__aenter__()
                session = ClientSession(read, write)
                await session.__aenter__()
                # … initialize, list_tools, etc. …
                return True
            except Exception as e:
                print(f"Connection error for server '{server_type}': {e}")
                return False

        else:
            print(f"Unsupported command for server {server_type}: {command}")
            return False


    async def _connect_internal(self, server_type, server_params):
        """Internal connection method to be wrapped with timeout"""
        if self.debug:
            print(f"Creating stdio context for server '{server_type}'...")
        stdio_context = stdio_client(server_params)

        if self.debug:
            print(f"Entering stdio context for server '{server_type}'...")
        read, write = await stdio_context.__aenter__()

        if self.debug:
            print(f"Creating client session for server '{server_type}'...")
        session = ClientSession(read, write)

        if self.debug:
            print(f"Entering client session for server '{server_type}'...")
        await session.__aenter__()

        if self.debug:
            print(f"Initializing session for server '{server_type}'...")
        await session.initialize()

        if self.debug:
            print(f"Getting available tools from server '{server_type}'...")
        tools_response = await session.list_tools()

        # Extract tools
        server_tools = []
        if self.debug:
            print(f"Tool response type: {type(tools_response)}")
            print(f"Tools attribute type: {type(tools_response.tools)}")
            if tools_response.tools:
                first_tool = tools_response.tools[0]
                print(f"First tool attributes: {dir(first_tool)}")

        for tool in tools_response.tools:
            tool_dict = {
                "name": getattr(tool, "name", "unknown"),
                "server": server_type,  # Tag with server type for routing
            }

            # Extract description safely
            if hasattr(tool, "description"):
                tool_dict["description"] = tool.description

            # Extract schema safely
            schema = None
            schema_attrs = ["input_schema", "schema", "inputSchema"]
            for attr in schema_attrs:
                if hasattr(tool, attr):
                    schema_attr = getattr(tool, attr)
                    if callable(schema_attr):  # If it's a method, call it
                        schema = schema_attr()
                    else:
                        schema = schema_attr
                    break

            # Process schema
            if schema:
                try:
                    if isinstance(schema, str):
                        tool_dict["input_schema"] = json.loads(
                            schema
                        )  # Parse if it's a string
                    else:
                        tool_dict["input_schema"] = (
                            schema  # Use directly if it's already a dict
                        )
                except (json.JSONDecodeError, TypeError):
                    tool_dict["input_schema"] = {"type": "object", "properties": {}}
            else:
                tool_dict["input_schema"] = {"type": "object", "properties": {}}

            server_tools.append(tool_dict)

        # Add these tools to our global tools list
        self.tools.extend(server_tools)

        print(f"Server '{server_type}' provides {len(server_tools)} tool(s)")

        return {
            "session": session,
            "stdio_context": stdio_context,
            "tools": server_tools,
        }

    async def process_query(self, query, max_iterations=100):
        """Process a user query through Claude and execute any tool calls iteratively until a final answer is reached"""
        if not self.sessions:
            return "Error: Not connected to any MCP servers"

        # Prepare tools for Claude
        claude_tools = []
        for tool in self.tools:
            claude_tool = {
                "name": tool["name"],
                "description": tool.get(
                    "description", f"Tool from {tool['server']} server"
                ),
                "input_schema": tool["input_schema"],
            }
            claude_tools.append(claude_tool)

        # Start with initial query
        messages = [{"role": "user", "content": query}]

        # Track iterations and final response
        iteration = 0
        final_text = []

        try:
            # Continue processing until max iterations or Claude provides a definitive answer
            while iteration < max_iterations:

                iteration += 1
                print(f"Starting iteration {iteration}...")

                response = self.llm.messages.create(
                    model="claude-3-7-sonnet-20250219",
                    max_tokens=1000,
                    messages=messages,
                    tools=claude_tools,
                )

                # Flag to track if tool was used in this iteration
                tool_used = False
                iteration_text = []

                # Process response content
                for content in response.content:
                    if content.type == "text":
                        iteration_text.append(content.text)
                    elif content.type == "tool_use":
                        # If tool call, execute it on the appropriate MCP server
                        tool_used = True
                        tool_name = content.name
                        tool_args = content.input
                        tool_use_id = f"{tool_name}_{int(time.time())}_{iteration}"

                        # Find which server this tool belongs to
                        target_server = None
                        for tool in self.tools:
                            if tool["name"] == tool_name:
                                target_server = tool["server"]
                                break

                        if not target_server or target_server not in self.sessions:
                            tool_error = f"[Error: Tool {tool_name} not available or server not connected]"
                            iteration_text.append(tool_error)

                            # Add error as a tool result message
                            messages.append(
                                {
                                    "role": "assistant",
                                    "content": [
                                        {
                                            "type": "tool_use",
                                            "id": tool_use_id,
                                            "name": tool_name,
                                            "input": tool_args,
                                        }
                                    ],
                                }
                            )

                            messages.append(
                                {
                                    "role": "user",
                                    "content": [
                                        {
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": tool_error,
                                        }
                                    ],
                                }
                            )
                            continue

                        tool_call_msg = f"[Iteration {iteration}: Calling tool {tool_name} on server {target_server}]"
                        print(tool_call_msg)

                        try:
                            # Execute the tool
                            session = self.sessions[target_server]["session"]
                            result = await session.call_tool(
                                name=tool_name, arguments=tool_args
                            )

                            result_text = str(result)

                            # Add tool use to message history
                            messages.append(
                                {
                                    "role": "assistant",
                                    "content": [
                                        {
                                            "type": "tool_use",
                                            "id": tool_use_id,
                                            "name": tool_name,
                                            "input": tool_args,
                                        }
                                    ],
                                }
                            )

                            # Add tool result to message history
                            messages.append(
                                {
                                    "role": "user",
                                    "content": [
                                        {
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": result_text,
                                        }
                                    ],
                                }
                            )

                        except Exception as tool_error:
                            error_msg = f"Error executing tool: {tool_error}"
                            iteration_text.append(error_msg)

                            # Add error as a tool result message
                            messages.append(
                                {
                                    "role": "assistant",
                                    "content": [
                                        {
                                            "type": "tool_use",
                                            "id": tool_use_id,
                                            "name": tool_name,
                                            "input": tool_args,
                                        }
                                    ],
                                }
                            )

                            messages.append(
                                {
                                    "role": "user",
                                    "content": [
                                        {
                                            "type": "tool_result",
                                            "tool_use_id": tool_use_id,
                                            "content": error_msg,
                                        }
                                    ],
                                }
                            )

                # If no tools were used, we have a final answer
                if not tool_used:
                    final_text.extend(iteration_text)
                    print(
                        f"Iteration {iteration}: No tools used, returning final answer."
                    )
                    break

                # If this was the last permitted iteration, add a final call to Claude for summary
                if iteration == max_iterations and tool_used:
                    print(
                        f"Reached maximum iterations ({max_iterations}). Getting final summary..."
                    )

                    # Add a prompt for final summary
                    messages.append(
                        {
                            "role": "user",
                            "content": "You've used several tools to help answer my question. Please provide a final summary of what you've found and your complete answer to my original query.",
                        }
                    )

                    final_response = self.llm.messages.create(
                        model="claude-3-7-sonnet-20250219",
                        max_tokens=1000,
                        messages=messages,
                    )

                    for content in final_response.content:
                        if content.type == "text":
                            final_text.append(content.text)

            # If we've reached max iterations, note that in the response
            if iteration >= max_iterations and not final_text:
                final_text.append(
                    f"[Reached maximum number of iterations ({max_iterations}) without a definitive answer]"
                )
                final_text.extend(iteration_text)

            return "\n".join(final_text)

        except Exception as e:
            return f"Error processing query: {e}"

    async def chat_loop(self, max_iterations=100):
        """Run an interactive chat loop"""
        print("\nMCP Claude Client Started!")
        print(
            f"Connected to {len(self.sessions)} servers with {len(self.tools)} total tools available"
        )
        print(f"Tool use iteration limit: {max_iterations}")
        print("Type your queries or 'quit' to exit.")

        # Display available tools
        print("\nAvailable tools:")
        for tool in self.tools:
            print(f"  - {tool['name']} (from {tool['server']})")

        while True:
            try:
                message = input("\nQuery: ")
                if message.lower() == "quit":
                    break

                response = await self.process_query(
                    message, max_iterations=max_iterations
                )
                print("\n" + response)

            except KeyboardInterrupt:
                print("\nExiting...")
                break

    async def cleanup(self):
        for server_type, session_data in self.sessions.items():

             if session_data.get("session"):
                 try:
                     await session_data["session"].__aexit__(None, None, None)
                 except RuntimeError as e:
                     if "cancel scope" not in str(e).lower():
                         print(f"Error closing LLM session for '{server_type}': {e}")
                 except Exception as e:
                     print(f"Error closing LLM session for '{server_type}': {e}")

             stdio_ctx = session_data.get("stdio_context")
             if stdio_ctx:
                 try:
                     await stdio_ctx.__aexit__(None, None, None)
                 except RuntimeError as e:
                     if "cancel scope" not in str(e).lower():
                         print(f"Error closing stdio/websocket for '{server_type}': {e}")
                 except Exception as e:
                     print(f"Error during cleanup for '{server_type}': {e}")


async def main():
    parser = argparse.ArgumentParser(description="MCP Claude Client")
    parser.add_argument(
        "--config", default="utils/cbmcp/config.json", help="Path to config file"
    )
    parser.add_argument(
        "--servers",
        default=None,
        help="Comma-separated list of server types to use from config",
    )
    parser.add_argument("--debug", action="store_true", help="Enable debug mode")
    parser.add_argument(
        "--timeout",
        type=int,
        default=60,
        help="Connection timeout in seconds per server",
    )
    parser.add_argument(
        "--max-iterations",
        type=int,
        default=100,
        help="Maximum number of tool use iterations",
    )
    args = parser.parse_args()

    print(f"Using config: {args.config}")

    # Parse server types
    server_types = None
    if args.servers:
        server_types = [s.strip() for s in args.servers.split(",")]
        print(f"Selected servers: {', '.join(server_types)}")
    else:
        print(
            "No specific servers selected, will try to connect to all available servers"
        )

    client = MCPClaudeClient(args.config, server_types, args.debug)

    try:
        # Try connecting with timeout
        if await client.connect_all(timeout=args.timeout):
            await client.chat_loop(max_iterations=args.max_iterations)
        else:
            print(
                "\nAll connection attempts failed. Please check the MCP server configurations and try again."
            )

            # Provide advice
            print("\nTroubleshooting steps:")
            print(
                "1. Make sure Node.js and NPM are installed (run 'node --version' to check)"
            )
            print("2. Make sure NPX is available (run 'npx --version' to check)")
            print(
                "3. Try installing the MCP packages manually: 'npm install -g @modelcontextprotocol/server-filesystem'"
            )
            print("4. Check if the directories in config exist")
            print("5. Verify that your environment variables are set correctly")
            print(
                "6. Try running the MCP servers manually from another terminal window"
            )
            print("7. Run this script with --debug flag for more information")
    finally:
        await client.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Script terminated by user")
    except Exception as e:
        print(f"Error: {e}")
        import traceback

        traceback.print_exc()
