import asyncio
from mcp.server import Server
import mcp.types as types
from system_tools import find_and_launch_app, find_file
import pyautogui
import os

app = Server("jarvis-windows-mcp")

@app.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="launch_application",
            description="Searches the Windows Start Menu and Desktop to launch a native application or UWP app (e.g. Spotify, Notepad).",
            inputSchema={
                "type": "object",
                "properties": {
                    "app_name": {"type": "string", "description": "The exact or partial name of the application."}
                },
                "required": ["app_name"]
            }
        ),
        types.Tool(
            name="find_file",
            description="Searches the Windows PC globally for a specific file by name and returns its absolute path.",
            inputSchema={
                "type": "object",
                "properties": {
                    "file_name": {"type": "string", "description": "The name of the file to search for."}
                },
                "required": ["file_name"]
            }
        ),
        types.Tool(
            name="adjust_volume",
            description="Adjusts the Windows system volume natively using keyboard hotkeys.",
            inputSchema={
                "type": "object",
                "properties": {
                    "level": {"type": "integer", "description": "Volume level from 0 to 100."}
                },
                "required": ["level"]
            }
        )
    ]

@app.call_tool()
async def handle_call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name == "launch_application":
        app_name = arguments.get("app_name")
        success = find_and_launch_app(app_name)
        if success:
            return [types.TextContent(type="text", text=f"Successfully launched {app_name}.")]
        return [types.TextContent(type="text", text=f"Could not find {app_name} on this PC.")]
        
    elif name == "find_file":
        file_name = arguments.get("file_name")
        path = find_file(file_name)
        return [types.TextContent(type="text", text=f"Search result: {path}")]
        
    elif name == "adjust_volume":
        vol = arguments.get("level")
        if not (0 <= vol <= 100):
            return [types.TextContent(type="text", text="Volume must be between 0 and 100.")]
        pyautogui.press('volumemute')
        pyautogui.press('volumemute')
        for _ in range(50):
            pyautogui.press('volumedown')
        for _ in range(vol // 2):
            pyautogui.press('volumeup')
        return [types.TextContent(type="text", text=f"Set system volume to {vol}%")]
        
    raise ValueError(f"Unknown tool: {name}")

async def main():
    from mcp.server.stdio import stdio_server
    async with stdio_server() as (read_stream, write_stream):
        await app.run(read_stream, write_stream, app.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
