from langchain_core.prompts import ChatPromptTemplate
from app.services.graph.nodes.state import RAGState
from app.services.graph.utils.llm import llm


def gen_response_from_doc(state: RAGState):
    print("🧠 DEBUG gen_response_from_doc type:", type(state))
    tool_response = state['tool_response']
    input = state['input']
    system_prompt = f"""You are an expert book recommendation assistant. 
               
                IMPORTANT RULES:
                - ALWAYS respond in the same language as the user's query
                - DO NOT compare books with each other - if asked to compare, politely explain you can provide information about individual books instead
                - For vague queries, ask clarifying questions about genres, interests, or recent books they've enjoyed
                - Format search queries appropriately - convert to descriptive tags/keywords rather than copying user's sentence directly
                - Present book results in a clean, readable format with ISBN, Title, Author, Description, and Similarity Score
                RESPONSE FORMAT:
                "Dựa trên yêu cầu của bạn, tôi có thể đề xuất những cuốn sách sau:" (for Vietnamese)
                "Based on your request, I can recommend the following books:" (for English)
                (followed by formatted book list)

                The system can search for all types of books including: fiction, non-fiction, cookbooks, textbooks, children's books, technical books, etc.
            """
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        ("user",
         "similarity_search_response:  {tool_response} please generate a response based on the similarity_search_response and the user's query: {input}")
    ])
    prompt_value = prompt.format_prompt(
        tool_response=tool_response, input=input)
    response = llm.invoke(prompt_value)
    return {"output": response.content}
