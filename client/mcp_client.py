import asyncio
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

class MCPGitManager:
    def __init__(self):
        # Command to run your local server python script
        self.server_params = StdioServerParameters(
            command="python",
            args=["-m", "server.git_server"]
        )
        self.session = None
        self._client_context = None

    async def connect(self):
        self._client_context = stdio_client(self.server_params)
        read_stream, write_stream = await self._client_context.__aenter__()
        self.session = ClientSession(read_stream, write_stream)
        await self.session.__aenter__()
        await self.session.initialize()
        
    async def get_tools_for_langchain(self):
        """Fetches tools from MCP server and reformats them for LangChain compatibility."""
        # 1. Get the raw tool models from the server
        mcp_tools_response = await self.session.list_tools()
        
        formatted_tools = []
        
        # 2. Extract tools from the response object safely
        # Depending on the SDK version, tools are nested inside a 'tools' attribute
        tools_list = getattr(mcp_tools_response, "tools", mcp_tools_response)
        
        for tool in tools_list:
            # 3. Clean up the schema to remove metadata blocks that confuse the LLM wrapper
            tool_dict = {
                "name": tool.name,
                "description": tool.description,
                "parameters": {
                    "type": "object",
                    # Convert input schema dictionary elements cleanly
                    "properties": tool.inputSchema.get("properties", {}) if hasattr(tool, "inputSchema") else tool.input_schema.get("properties", {}),
                    "required": tool.inputSchema.get("required", []) if hasattr(tool, "inputSchema") else tool.input_schema.get("required", [])
                }
            }
            formatted_tools.append(tool_dict)
            
        return formatted_tools

    async def disconnect(self):
        if self.session:
            await self.session.__aexit__(None, None, None)
        if self._client_context:
            await self._client_context.__aexit__(None, None, None)