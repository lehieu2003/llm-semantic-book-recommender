import os
import requests
from bs4 import BeautifulSoup
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
from langchain.tools import Tool
from langchain_community.utilities import GoogleSearchAPIWrapper

# --- 1) Khởi tạo key & Google Search wrapper ---
gemini_api_key = "AIzaSyBms2CQU-kPlnebjKquAwoaVxmPNjowlcw"
google_search_api_key = 'AIzaSyBDCK25j17cq8XsEO2lcqfLV4vb3KegeGU'
google_cse_id = "b11b27716bfb545bb"

search = GoogleSearchAPIWrapper(
    google_api_key=google_search_api_key,
    google_cse_id=google_cse_id,
)

# --- 2) Tool: Web scraper (giữ nguyên) ---
def scrape_web_page(url: str) -> str:
    print(f"---  scraping url: {url} ---")
    try:
        headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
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

# --- 3) Tool: Google search (giữ nguyên) ---
search_tool = Tool(
    name="google_search",
    description="Dùng để tìm kiếm thông tin mới nhất trên Google. Trả về một danh sách kết quả dạng text.",
    func=search.run,
)

# --- 4) Tool mới: Tìm link mua sách ---
# Sử dụng các sàn phổ biến ở VN: Tiki, Fahasa, Vinabook, Phương Nam, Shopee, Lazada.
# --- Tool: tìm link mua sách (Việt Nam + Quốc tế) ---
def find_purchase_links(book_title_author: str) -> str:
    """
    Tìm link mua sách từ các sàn Việt Nam (Tiki, Fahasa, Vinabook, Phương Nam, Shopee, Lazada)
    và các nguồn quốc tế (Amazon, Book Depository, Barnes & Noble, AbeBooks, Goodreads, Kobo, Google Books).
    """
    marketplaces_vn = [
        "site:tiki.vn",
        "site:fahasa.com",
        "site:vinabook.com",
        "site:nhasachphuongnam.com",
        "site:shopee.vn",
        "site:lazada.vn",
    ]

    marketplaces_global = [
        "site:amazon.com",
        "site:amazon.co.uk",
        "site:bookdepository.com",
        "site:barnesandnoble.com",
        "site:abebooks.com",
        "site:goodreads.com",
        "site:kobo.com",
        "site:books.google.com",
    ]

    # Gộp cả hai danh sách, ưu tiên quốc tế trước nếu người dùng ở ngoài VN
    marketplaces = marketplaces_global + marketplaces_vn

    query = f"\"{book_title_author}\" buy book OR purchase book OR buy novel " + " OR ".join(marketplaces)

    try:
        results = search.results(query, num_results=10)  # Lấy 10 kết quả đầu
    except Exception as e:
        return f"Không tìm được link mua do lỗi: {e}"

    if not results:
        return "Chưa tìm thấy link mua phù hợp."

    seen_domains = set()
    picked = []
    for item in results:
        link = item.get("link", "")
        if not link:
            continue
        try:
            domain = link.split("/")[2]
        except Exception:
            domain = link
        if domain not in seen_domains:
            seen_domains.add(domain)
            picked.append(f"- {item.get('title','Mua sách')}: {link}")
        if len(picked) >= 5:
            break

    return "\n".join(picked) if picked else "Chưa tìm thấy link mua phù hợp."

buy_link_tool = Tool(
    name="buy_link_search",
    description=(
        "Tìm 2–3 link mua sách (VN) cho một tiêu đề + tác giả. "
        "Đầu vào nên là 'Tiêu đề - Tác giả'. Trả về danh sách link từ Tiki/Fahasa/Vinabook/Phuong Nam/Shopee/Lazada/Amazon/Goodreads/kobo/bookdepository/barnesandnoble/abebooks."
    ),
    func=find_purchase_links,
)

tools = [search_tool, scraper_tool, buy_link_tool]

# --- 5) Khởi tạo LLM ---
print("Khởi tạo mô hình Gemini...")
llm = ChatGoogleGenerativeAI(
    model="gemini-2.0-flash",
    google_api_key=gemini_api_key,
    temperature=0.3
)

# --- 6) Prompt ReAct: yêu cầu TÓM TẮT + LINK MUA ---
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

YÊU CẦU QUAN TRỌNG:
- Với mỗi cuốn sách, hãy ghi: TÊN SÁCH – TÁC GIẢ (nếu có), TÓM TẮT ~50 từ, và 2–3 LINK MUA SÁCH.
- Để lấy link mua, hãy dùng công cụ 'buy_link_search' với đầu vào dạng "Tiêu đề - Tác giả".
- Nếu không chắc cuốn đó đúng chủ đề, hãy kiểm tra ngắn gọn với 'google_search' trước.

Bắt đầu!

Question: {input}
Thought:{agent_scratchpad}
"""

prompt = PromptTemplate.from_template(react_prompt_template)

# --- 7) Tạo agent & executor ---
agent = create_react_agent(llm, tools, prompt)
agent_executor = AgentExecutor(
    agent=agent,
    tools=tools,
    verbose=True,
    handle_parsing_errors=True,
    max_iterations=10
)

# --- 8) Chạy Agent ---
print("\n--- Bắt đầu chạy Agent ---")
user_question = "Hãy liệt kê 5 cuốn sách của Nguyễn Nhật Ánh về tình bạn và tóm tắt nội dung của từng cuốn sách trong 50 từ."
result = agent_executor.invoke({"input": user_question})

print("\n--- Kết quả cuối cùng ---")
print(result["output"])


