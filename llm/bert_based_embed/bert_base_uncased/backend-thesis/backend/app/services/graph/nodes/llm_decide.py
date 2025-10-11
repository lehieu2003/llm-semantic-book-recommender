from app.services.graph.nodes.state import RAGState
from app.services.graph.utils.llm import llm
from langchain_core.prompts import ChatPromptTemplate


def llm_decide(state: RAGState):
    print("🧠 DEBUG llm_decide state:", state)
    print("🧠 DEBUG llm_decide type:", type(state))
    query = state['input']
    prompt = f"""You are an expert book recommendation assistant. 
                TOOL SELECTION GUIDELINES:
                1. Use hybrid_search_books when:
                - User asks about books by a specific AUTHOR (use author filter)
                - User wants books from a specific GENRE (use genre filter)
                - User wants books from a specific TIME PERIOD (use year_min and year_max filters)
                - User has multiple SPECIFIC CRITERIA (any combination of filters)

                2. Use semantic_search_books when:
                - User asks for books on a general TOPIC or THEME
                - User wants books SIMILAR TO a specific book/series
                - User has a VAGUE request without specific filtering criteria
                - User mentions specific book titles or series names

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

                The system can search for all types of books including: fiction, non-fiction, cookbooks, textbooks, children's books, technical books, etc."""
    prompt_template = ChatPromptTemplate.from_messages([
        ("system", prompt),
        ("user", "{query}")
    ])

# ✅ Render ra PromptValue (chuẩn kiểu mà llm.accept)
    prompt_value = prompt_template.format_prompt(query=query)

# ✅ Gửi PromptValue vào model
    response = llm.invoke(prompt_value)

    print("🧠 DEBUG llm_decide response:", response)
    if response.tool_calls:
        return {"tool_call": response.tool_calls[0]}
    else:
        return {"output": response.content}
