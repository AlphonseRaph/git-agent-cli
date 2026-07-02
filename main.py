import asyncio
import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq # <--- New import statement

# Import your graph compiler and MCP client logic
from client.mcp_client import MCPGitManager
from client.agent_graph import compile_git_agent

load_dotenv()

def initialize_groq_llm():
    """
    Initializes the ultra-fast Groq execution engine.
    This natively handles large tool schemas without connection drops.
    """
    if not os.environ.get("GROQ_API_KEY"):
        raise ValueError("Please set the GROQ_API_KEY environment variable in your .env file.")

    llm = ChatGroq(
        model="llama-3.3-70b-versatile", # <--- Updated to Groq's active production model
        temperature=0,                 
        max_retries=3
    )
    return llm

async def main():
    print("🤖 Booting up Local Git Automation Agent (Powered by Groq)...")
    
    try:
        llm = initialize_groq_llm()
    except Exception as e:
        print(f"❌ Failed to initialize Groq: {e}")
        return

    # Initialize the MCP Process Manager
    mcp_manager = MCPGitManager()
    await mcp_manager.connect()
    print("🔗 Connected to Git MCP Server.")
    
    try:
        # Pull tool schemas exposed by your server
        available_mcp_tools = await mcp_manager.get_tools_for_langchain()
        
        # Compile your LangGraph Execution Machine
        print("🧱 Compiling LangGraph State Machine...")
        compiled_graph = compile_git_agent(llm, available_mcp_tools, mcp_manager.session)
        
        print("\n🚀 Ready for commands! Type 'exit' to quit.")
        
        while True:
            user_input = input("\ngit-agent> ")
            if user_input.lower() in ["exit", "quit"]:
                break
            
            if not user_input.strip():
                continue

            initial_state = {"messages": [HumanMessage(content=user_input)]}
            print(f"Thinking and orchestrating plan...")
            
            async for event in compiled_graph.astream(initial_state):
                for node_name, state_update in event.items():
                    if node_name == "agent":
                        message = state_update["messages"][0]
                        if message.content:
                            print(f"\n🤖 Agent: {message.content}")
                        if message.tool_calls:
                            for tool in message.tool_calls:
                                print(f"🛠️  [Plan] Requesting Tool: {tool['name']}")
                                print(f"    Arguments: {tool['args']}")
                    
                    elif node_name == "tools":
                        tool_msg = state_update["messages"][0]
                        print(f"📄 [MCP Server Result]: {tool_msg.content[:250]}")
                            
    except Exception as e:
        print(f"\n💥 Runtime Error encountered: {e}")
    finally:
        print("\n🔌 Shutting down background MCP channels safely...")
        await mcp_manager.disconnect()
        print("👋 Goodbye.")

if __name__ == "__main__":
    asyncio.run(main())