from langchain_core.prompts import ChatPromptTemplate
from pydantic import Field
from pydantic import BaseModel
from langchain_core.output_parsers import JsonOutputParser

from app.services.llm.model import llm
from app.services.llm.nodes.state import RAGState


class BookItem(BaseModel):
    book_title: str = Field(description="Name of the book")
    source_name: str = Field(description="Name of the website or source")
    link: str = Field(description="URL to the source")
    description: str = Field(description="Description of the book if available")
parser = JsonOutputParser(pydantic_object=BookItem)

prompt =""
with open("prompts/clear_search_result.md", "r", encoding="utf-8") as f:
    prompt = f.read()
prompt_template = ChatPromptTemplate.from_template(prompt)
# add after tool_node
chain = prompt_template | llm | parser
def clean_search(state: RAGState):
    print(f"🔍 DEBUG - Clean search called")
    last_message = state['messages'][-1]

    content = last_message.content
    result = chain.invoke({
        "input_data": content,
        "format_instructions": parser.get_format_instructions()
    })
    last_message.content = result
    return {
        "messages": [last_message]
    }
def check_if_google_search(state: RAGState)->str:
    messages = state['messages']
    tool_call = messages[-1].name 
    if tool_call == "google_search":
        return "clean_the_search_result"
    return "continue"