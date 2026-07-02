from typing import Annotated
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import tools_condition
from langchain_core.messages import BaseMessage, ToolMessage

class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]

def compile_git_agent(llm, mcp_tools, mcp_session):
    """
    Compiles the LangGraph state machine.
    :param llm: Your instantiated LangChain LLM
    :param mcp_tools: The formatted dictionary tool schemas for the LLM
    :param mcp_session: The active MCP ClientSession to run commands on
    """
    
    # 1. Bind the clean tool definitions to your Hugging Face LLM
    llm_with_tools = llm.bind_tools(mcp_tools)

    # 2. The Brain Node
    def agent_node(state: AgentState):
        response = llm_with_tools.invoke(state["messages"])
        return {"messages": [response]}

    # 3. Custom Dynamic Tool Execution Node
    async def tools_node(state: AgentState):
        last_message = state["messages"][-1]
        tool_outputs = []
        
        # Look at what tools the LLM requested
        for tool_call in last_message.tool_calls:
            tool_name = tool_call["name"]
            tool_args = tool_call["args"]
            tool_id = tool_call["id"]
            
            try:
                # Fire the tool call across the stdio transport directly to your server process
                result = await mcp_session.call_tool(tool_name, tool_args)
                # Extract text payload response
                content = result.content[0].text if result.content else "Executed successfully with no text return."
            except Exception as e:
                content = f"Error executing tool: {str(e)}"
                
            # Append as a ToolMessage so the graph history stays clean
            tool_outputs.append(ToolMessage(content=content, tool_call_id=tool_id, name=tool_name))
            
        return {"messages": tool_outputs}

    # 4. Build Structure
    workflow = StateGraph(AgentState)
    workflow.add_node("agent", agent_node)
    workflow.add_node("tools", tools_node) # Using our custom async execution block

    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges(
        "agent",
        tools_condition, 
        {"tools": "tools", END: END}
    )
    workflow.add_edge("tools", "agent")

    return workflow.compile()