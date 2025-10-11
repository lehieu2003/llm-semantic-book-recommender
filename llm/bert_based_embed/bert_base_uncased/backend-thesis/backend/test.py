import os
import requests
from bs4 import BeautifulSoup
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
from langchain.tools import Tool
from langchain_community.utilities import GoogleSearchAPIWrapper

try:
    # Key cho Gemini
    gemini_api_key = "AIzaSyBms2CQU-kPlnebjKquAwoaVxmPNjowlcw"
    # Keys cho Google Search
    google_search_api_key = 'AIzaSyBDCK25j17cq8XsEO2lcqfLV4vb3KegeGU'
    google_cse_id = "b11b27716bfb545bb"
except KeyError as e:
    print(f"LỖI: Vui lòng đặt biến môi trường {e}.")
    exit()
search = GoogleSearchAPIWrapper(
    google_api_key=google_search_api_key,
    google_cse_id=google_cse_id,
)
search_tool = Tool(
    name="google_search",
    description="Dùng để tìm kiếm thông tin mới nhất trên Google. Trả về một danh sách kết quả.",
    func=search.run,
)


def scrape_web_page(url: str) -> str:

    print(f"---  scraping url: {url} ---")
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()  # Ném lỗi nếu request thất bại (e.g., 404, 500)
        soup = BeautifulSoup(response.content, 'html.parser')
        for script_or_style in soup(["script", "style", "nav", "footer", "header"]):
            script_or_style.decompose()
        text = soup.body.get_text(separator='\n', strip=True)
        return text[:4000]
    except Exception as e:
        return f"Lỗi khi đọc URL {url}: {e}"

scraper_tool = Tool(
    name="web_scraper",
    description="Dùng để đọc nội dung của một trang web khi có URL. Đầu vào là một URL duy nhất.",
    func=scrape_web_page,
)


tools = [search_tool, scraper_tool]

print("Khởi tạo mô hình Gemini...")
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    google_api_key=gemini_api_key,
    temperature=0.3 
)

react_prompt_template = """
Bạn là một trợ lý AI hữu ích. Hãy trả lời câu hỏi của người dùng một cách tốt nhất có thể.
Bạn có quyền truy cập vào các công cụ sau:

{tools}

Sử dụng định dạng sau:

Question: câu hỏi bạn phải trả lời
Thought: bạn nên luôn suy nghĩ về những gì cần làm
Action: hành động cần thực hiện, phải là một trong các công cụ sau [{tool_names}]
Action Input: đầu vào cho hành động
Observation: kết quả của hành động
... (Thought/Action/Action Input/Observation này có thể lặp lại N lần)
Thought: Bây giờ tôi đã biết câu trả lời cuối cùng
Final Answer: câu trả lời cuối cùng cho câu hỏi ban đầu

Bắt đầu!

Question: {input}
Thought:{agent_scratchpad}
"""

prompt = PromptTemplate.from_template(react_prompt_template)


agent = create_react_agent(llm, tools, prompt)


agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True, # Đặt là True để xem quá trình Agent suy nghĩ và hành động
    handle_parsing_errors=True, # Xử lý lỗi nếu LLM trả về định dạng sai
    max_iterations=10 # Giới hạn số vòng lặp để tránh chạy vô hạn
)

# --- 5. Chạy Agent với câu hỏi ---
print("\n--- Bắt đầu chạy Agent ---")
user_question = " Hãy liệt kê 5 cuốn sách của nguyễn nhật ánh về tình bạn và tóm tắt nội dung của từng cuốn sách trong 50 từ. Nếu có thể hãy cung cấp link mua sách online với giá tốt nhất."

result = agent_executor.invoke({"input": user_question})

print("\n--- Kết quả cuối cùng ---")
print(result["output"])