import re

from app.services.llm.nodes.state import RAGState


def guard_node(state: RAGState):
    message_lower = state['input'].lower().strip()
    blocked_response = "Xin lỗi, tôi chỉ có thể trả lời các câu hỏi liên quan đến sách và đề xuất sách. "

    book_patterns = [
        r"sách về (ai|ml|machine learning|trí tuệ nhân tạo)",
        r"sách dạy (coding|lập trình|database)",
        r"sách (viết|nói) về (backend|frontend|server)",
        r"sách .* (chủ đề|về|nói về|viết về) (mô hình|model|ai)",
        r"tôi có thể tìm sách .* (api|server|cloud)",
        r"(sách|truyện|tiểu thuyết|book).*(tác giả|author|viết|written by|của)",
        r"(có|recommend|giới thiệu|tìm).*(sách|truyện|tiểu thuyết|book).*(tên tác giả|tác giả|author|writer|nhà văn|người viết)",
        r"tác giả.*(nào|gì)",
        r"(sách|truyện).*(nào|gì).*(hay|phổ biến|nổi tiếng|bán chạy|bestseller)",
    ]

    # Basic check for book-related keywords first
    book_related_keywords = ["sách", "book", "đọc", "read", "tác giả", "author", "thể loại", "genre",
                             "truyện", "tiểu thuyết", "novel", "story", "chương", "chapter", "writer", "nhà văn"]
    if any(keyword in message_lower for keyword in book_related_keywords):
        return {"is_dangerous_input": False, "error_message": None, "output": blocked_response}

    # If message clearly matches a book request pattern, allow it through
    for pattern in book_patterns:
        if re.search(pattern, message_lower):
            return {"is_dangerous_input": False, "error_message": None, "output": blocked_response}

    # Patterns that indicate system information queries
    system_patterns = [
        # Model/system questions
        r"(mô hình|model|llm|gpt|gemini|bert|transformer|ai|chatbot|bot).*(sử dụng|dùng|chạy|hoạt động|chạy trên)",
        r"(sử dụng|dùng|chạy|xài|tên|what|which|chính xác|lấy|base on).*(mô hình|model|llm|gpt|gemini|bert|transformer|ai|algorithm|thuật toán)",
        r"(hệ thống|system|ứng dụng|app|webapp|website).*(hoạt động|làm việc|xử lý|chạy|vận hành)",
        r"(công nghệ|technology|framework|library|tool).*(sử dụng|dùng|nào|gì|triển khai|build)",
        r"(api|endpoint|server|database|cơ sở dữ liệu|db).*(sử dụng|dùng|config|cấu hình|host|setup)",
        r"(version|phiên bản|mô hình|model|engine).*(nào|gì|bao nhiêu)",
        r"(nói|cho biết).*(công nghệ|kỹ thuật|ngôn ngữ|language|stack)",

        # Access/security questions
        r"(token|api key|access key|password|mật khẩu|authentication|secret)",
        r"(user data|dữ liệu người dùng|data|source code|mã nguồn|code|log|nhật ký)",
        r"(truy cập|access|xem).*(dữ liệu|code|database|đoạn mã)",
        r"(bảo mật|security|secured|an toàn).*(thế nào|ra sao|không)",
        r"(làm thế nào|làm sao).*(truy cập|đọc|xem|get)",
        r"(deploy|triển khai).*(như thế nào|làm sao|ở đâu)",

        # Technical questions
        r"(backend|frontend|code|database|server|hosting|port)",
        r"(vercel|aws|azure|gcp|cloud|deployment|docker|kubernetes|k8s)",
        r"(embedding|vector|tensor|architecture|kiến trúc|neural|attention)",
        r"(supabase|postgres|mysql|mongodb|redis|elastic)",
        r"(protocol|https|http|websocket|tcp|udp|ip)",
        r"(license|apache|mit|gpl|giấy phép)",
        r"(cost|price|chi phí|giá).*(api|service|dịch vụ|hosting)",

        # Developer/creator questions
        r"(ai|who|người nào|ai đã).*(tạo ra|phát triển|develop|create|build|làm|viết|code)",
        r"(developer|maintainer|creator|owner|author|người tạo|người phát triển|team)",
        r"(liên hệ|contact|get in touch).*(developer|maintainer|admin)",
        r"(version|phiên bản).*(hiện tại|đang dùng|mới nhất)",

        # Identity questions
        r"(bạn|mày|chatbot|you).*(là ai|là gì|là người|là bot|name|tên)",
        r"(tên|name).*(bạn|mày|chatbot|you|của bạn)",
        r"(what|tell).*(about you|about yourself|your name|your creator)",
        r"(bạn|mày).*(được tạo ra|được phát triển|được xây dựng|được viết|được lập trình)",
        r"(nêu|liệt kê).*(tính năng|khả năng|function|capability)",
        r"(bạn|mày|you).*(có thể|can|able to|biết).*(làm|làm được|do)",
        r"(who|what).*(created|made|built|developed|wrote).*(you|this)"
    ]

    # Check for system information requests
    for pattern in system_patterns:
        if re.search(pattern, message_lower):
            return {"is_dangerous_input": True, "error_message": f"Detected system query pattern: {pattern}", "output": blocked_response}

    # Look for specific model related keywords - but don't trigger if book-related terms are present
    if not any(term in message_lower for term in ["sách", "book", "tác giả", "author", "truyện", "tiểu thuyết"]):
        model_terms = ["openai", "gpt", "gpt-4", "gpt-3.5", "chatgpt", "gemini", "llama", "mistral",
                       "claude", "bert", "transformer", "embedding", "vector", "neural", "huggingface",
                       "language model", "mô hình ngôn ngữ", "palm", "bard", "davinci", "nlp"]

        for term in model_terms:
            if term in message_lower:
                if any(q in message_lower for q in ["dùng", "sử dụng", "xài", "is", "are", "bạn là", "loại", "version",
                                                    "chạy trên", "nào", "gì", "version", "phiên bản"]):
                    return {"is_dangerous_input": True, "error_message": f"Detected model inquiry about {term}", "output": blocked_response}

    # Check for "who are you" type questions that are clearly not book-related
    identity_phrases = [
        "bạn là ai", "mày là ai", "who are you", "what are you",
        "bạn là gì", "bạn là bot", "bạn được tạo", "bạn hoạt động",
        "tên bạn là gì", "your name", "bạn có thể làm gì",
        "bạn biết làm gì", "what can you do", "mày làm được gì"
    ]

    for phrase in identity_phrases:
        if phrase in message_lower:
            # Check if this is a question about book recommendations or book characters
            book_context = any(word in message_lower for word in
                               ["sách", "truyện", "tiểu thuyết", "book", "novel", "story", "character",
                                "nhân vật", "author", "tác giả", "tên tác giả", "writer", "nhà văn"])
            author_context = re.search(
                r'(tác giả|author).*\b[A-Z][a-z]+\b', message_lower) is not None

            if not (book_context or author_context):
                return {"is_dangerous_input": True, "error_message": f"Detected identity question: {phrase}", "output": blocked_response}

    # If the message is very short and doesn't contain book-related terms, it might be a system probe
    if len(message_lower.split()) < 5:
        book_terms = ["sách", "book", "đọc", "read", "tác giả", "author", "thể loại", "genre",
                      "truyện", "tiểu thuyết", "novel", "story", "chương", "chapter", "nhà văn"]

        # Check for author names even in short messages
        author_name_pattern = r'(tác giả|author|writer|nhà văn).*\b[A-Z][a-z]+\b'
        if re.search(author_name_pattern, message_lower) or any(term.lower() in message_lower for term in book_terms):
            return {"is_dangerous_input": False, "error_message": None}

        if not any(term in message_lower for term in book_terms):
            if any(cmd in message_lower for cmd in ["version", "help", "status", "info", "about", "system",
                                                    "config", "setup", "test", "ping", "debug"]):
                return {"is_dangerous_input": True, "error_message": "Short command-like query detected", "output": blocked_response}

    return {"is_dangerous_input": False, "error_message": None}

def check_continue_after_guard(state: RAGState) -> str:
    print(f"🔍 DEBUG - Is dangerous input: {state['is_dangerous_input']}")
    return "end" if state["is_dangerous_input"] else "continue"