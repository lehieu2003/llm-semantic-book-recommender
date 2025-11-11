
from app.services.llm.model import tools
from langgraph.prebuilt import ToolNode
tool_node = ToolNode(tools)
