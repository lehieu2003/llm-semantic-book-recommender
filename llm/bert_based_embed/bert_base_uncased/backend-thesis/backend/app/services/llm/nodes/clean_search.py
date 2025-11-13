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
    messages = state['messages']
    last_message = messages[-1]
    if last_message.name != "google_search":
        return {} # if the last message is not google_search, return empty
    print(f"🔍 DEBUG - Clean search called")

    content = last_message.content
    result = chain.invoke({
        "input_data": content,
        "format_instructions": parser.get_format_instructions()
    })
    last_message.content = result
    return {
        "messages": [last_message]
    }
