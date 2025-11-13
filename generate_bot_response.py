async def _generate_bot_response(self, session_id: str, override_last_user_message: str = None, is_follow_up: bool = False) -> Dict[str, Any]:
        # Double-check for system queries in overridden message
        if override_last_user_message:
            is_system_query, reason = self._detect_system_query(
                override_last_user_message)
            if is_system_query:
                print(
                    f"🛡️ System query detected in override message: '{override_last_user_message}'. Reason: {reason}")
                logger.warning(
                    f"System query detected and blocked in override: '{override_last_user_message[:50]}...'")

                return {
                    "success": True,
                    "response": "Xin lỗi, tôi chỉ có thể trả lời các câu hỏi liên quan đến sách và đề xuất sách. Bạn có thể hỏi tôi về sách yêu thích hoặc thể loại sách bạn quan tâm không?",
                    "fallback_used": True,
                    "context_books": []
                }

        conn = self.get_db_conn()
        if not conn:
            print("🔍 DEBUG ERROR - Database connection failed")
            return {"success": False, "error": "Database connection failed"}

        try:
            # First get user ID for this session
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT user_id FROM chat_sessions_bert_base
                    WHERE session_id = %s
                    """,
                    (session_id,)
                )
                session_info = cur.fetchone()
                user_id = session_info[0] if session_info else None

            # Get conversation history
            with conn.cursor() as cur:
                print(
                    f"🔍 DEBUG - Executing database query for session: {session_id}")
                cur.execute(
                    """
                    SELECT message_type AS role, message_content AS content, created_at
                    FROM chat_messages_bert_base
                    WHERE session_id = %s
                    ORDER BY created_at ASC
                    """,
                    (session_id,)
                )
                messages = cur.fetchall()
                print(
                    f"🔍 DEBUG - Retrieved {len(messages)} messages from database")

                if not messages:
                    print("🔍 DEBUG ERROR - No messages found")
                    return {"success": False, "error": "Message not found"}

                # Get the latest user message or use override message if provided
                if override_last_user_message:
                    latest_user_message = override_last_user_message
                    print(
                        f"🔍 DEBUG - Using override message: {latest_user_message}")
                else:
                    latest_user_message = next(
                        (msg[1] for msg in reversed(messages) if msg[0] == "user"), None)

                if not latest_user_message:
                    return {"success": False, "error": "No user message found"}

                try:
                    # Classify query to determine handling strategy
                    query_analysis = await self._classify_query(latest_user_message)
                    print(
                        f"🔍 DEBUG - Query classified as: {query_analysis.get('query_type')}")
                    logger.info(
                        f"Query classified as {query_analysis.get('query_type')}")

                    # Extract query parameters
                    query_type = query_analysis.get("query_type", "vague")
                    semantic_query = query_analysis.get(
                        "semantic_query", latest_user_message)
                    filters = query_analysis.get("structured_filters", {})
                    sort_by = query_analysis.get("sort_by", "relevance")

                    # Define tools based on query type
                    tools = [
                        # Basic semantic search (original)
                        {
                            "type": "function",
                            "function": {
                                "name": "semantic_search_books",
                                "description": "Search for books of ANY TYPE using semantic search. This tool can find all types of books: fiction, non-fiction, cookbooks, technical books, children's books, textbooks, etc.",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string", "description": "The search query. If user asks for books similar to a title, convert it to descriptive tags/genres instead of copying their sentence."},
                                        "top_k": {"type": "integer", "description": "The number of results to return"},
                                        "search_type": {"type": "string", "description": "The search type: semantic or exact"}
                                    },
                                    "required": ["query", "top_k", "search_type"]
                                }
                            }
                        },
                        # New hybrid search tool
                        {
                            "type": "function",
                            "function": {
                                "name": "hybrid_search_books",
                                "description": "Search for books using both semantic similarity and structured filters like author, year, genre, etc.",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "semantic_query": {"type": "string", "description": "The core semantic search terms"},
                                        "filters": {
                                            "type": "object",
                                            "properties": {
                                                "author": {"type": "string", "description": "Filter by author name"},
                                                "year_min": {"type": "integer", "description": "Minimum publication year"},
                                                "year_max": {"type": "integer", "description": "Maximum publication year"},
                                                "genre": {"type": "string", "description": "Filter by genre or category"},
                                                "min_pages": {"type": "integer", "description": "Minimum page count"},
                                                "max_pages": {"type": "integer", "description": "Maximum page count"},
                                                "language": {"type": "string", "description": "Filter by book language"}
                                            }
                                        },
                                        "sort_by": {"type": "string", "description": "How to sort results: relevance, year, rating, or popularity"},
                                        "limit": {"type": "integer", "description": "Number of results to return"}
                                    },
                                    "required": ["semantic_query"]
                                }
                            }
                        },
                        {
                            "type": "function",
                            "function": {
                                "name": "google_search_books",
                                "description": "Search for books using Google Search as a fallback when local search yields insufficient results.",
                                "parameters": {
                                    "type": "object",
                                    "properties": {
                                        "query": {"type": "string", "description": "The search query to use on Google"}
                                    },
                                    "required": ["query"]
                                }
                            }
                        }
                    ]

                    # Use a unified system prompt
                    system_prompt = """You are an expert book recommendation assistant. 

CRITICAL: YOU MUST ALWAYS USE A TOOL TO SEARCH FOR BOOKS!
- NEVER answer book queries from conversation history alone
- NEVER provide book information without calling a search tool first
- ALWAYS call one of the available search tools before responding

TOOL SELECTION GUIDELINES:
1. Use hybrid_search_books when:
   - User asks about books by a specific AUTHOR (use author filter)
   - User wants books from a specific GENRE (use genre filter)
   - User wants books from a specific TIME PERIOD (use year_min and year_max filters)
   - User has multiple SPECIFIC CRITERIA (any combination of filters)

2. Use semantic_search_books when:
   - User asks for books on a general TOPIC or THEME
   - User wants books SIMILAR TO a specific book/series
   - User mentions specific book titles or series names (e.g., "Mắt Biếc", "Harry Potter")
   - User has a VAGUE request without specific filtering criteria
   
3. Use google_search_books when:
   - You need to find books not in the local database
   - User asks for very specific books (e.g., "Mắt biếc", Vietnamese authors)
   - Local search returns poor similarity scores (< 0.80)
   - User specifically mentions searching online or Google
   

IMPORTANT RULES:
- MANDATORY: Call a search tool for EVERY book-related query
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
                except Exception as e:
                    logger.error(f"Error during query classification: {e}")

                payloadMessages = [
                    {"role": "system", "content": system_prompt},
                ]
                for message in messages:
                    payloadMessages.append(
                        {"role": message[0], "content": message[1]})

                print(
                    f"🔍 DEBUG - Prepared {len(payloadMessages)} messages for LLM")
                print(f"🔍 DEBUG - Calling LLM with model: gemini/gemini-2.0-flash")
                logger.info(
                    f"🔍 Calling LLM with {len(payloadMessages)} messages")

                response = completion(
                    model="gemini/gemini-2.0-flash",
                    messages=payloadMessages,
                    tools=tools,
                    tool_choice="auto"
                )

                print(f"🔍 DEBUG - LLM response received")
                print(
                    f"🔍 DEBUG - Has tool calls: {bool(response.choices[0].message.tool_calls)}")
                print(
                    f"🔍 DEBUG - First response content: {response.choices[0].message.content}")

                if (response.choices[0].message.tool_calls):
                    print(f"🔍 DEBUG - Processing tool call")
                    tool_call = response.choices[0].message.tool_calls[0]
                    function_name = tool_call.function.name
                    raw_params = tool_call.function.arguments
                    print(f"🔍 DEBUG - Tool function: {function_name}")
                    print(f"🔍 DEBUG - Raw tool params: {raw_params}")
                    print(f"🛠️ TOOL CALLED: {function_name}")

                    params_dict = json.loads(raw_params)
                    search_service = get_advanced_search_service()

                    # Handle different tool types
                    if function_name == "semantic_search_books":
                        # Process semantic search
                        search_query = params_dict["query"]
                        top_k = params_dict["top_k"]
                        search_type = params_dict["search_type"]

                        print(
                            f"🔍 DEBUG - Parsed params - query: '{search_query}', top_k: {top_k}, search_type: '{search_type}'")
                        print(
                            f"🔍 DEBUG - About to call semantic_search_v2 with query: '{search_query}', limit: {top_k}")
                        logger.info(
                            f"🔍 Calling semantic search with query: '{search_query}', limit: {top_k}")

                        search_results = await search_service.semantic_search_v2(
                            query=search_query,
                            limit=top_k,
                            threshold=0.5
                        )

                    elif function_name == "hybrid_search_books":
                        # Process hybrid search
                        semantic_query = params_dict["semantic_query"]
                        filters = params_dict.get("filters", {})
                        sort_by = params_dict.get("sort_by", "relevance")
                        limit = params_dict.get("limit", 10)

                        print(
                            f"🔍 DEBUG - Hybrid search - query: '{semantic_query}', filters: {filters}, sort: {sort_by}")
                        logger.info(
                            f"🔍 Calling hybrid search with query: '{semantic_query}', filters: {filters}")

                        # The function expects parameters in a different order/name
                        search_results = await search_service.hybrid_search(
                            semantic_query,
                            filters,
                            sort_by,
                            limit
                        )
                    elif function_name == "google_search_books":
                        search_query = params_dict["query"]
                        print(f"🔍 DEBUG - Calling google_search_books")
                        logger.info(
                            f"🔍 Calling Google search with query: '{search_query}'")

                        search_results = await self._google_search_books(search_query)

                        if search_results.get("success"):
                            combined_results = {
                                "books": [],
                                "google_search_results": search_results.get("google_search_results", ""),
                                "scraped_content": search_results.get("scraped_content", []),
                                "book_links": search_results.get("book_links", [])
                            }
                            fallback_used = True
                            sources = ["google_search"]
                        else:
                            combined_results = {"books": [],
                                                "error": "Google search failed"}
                            fallback_used = True
                            sources = ["google_search_failed"]

                    print(
                        f"🔍 DEBUG - Search results type: {type(search_results)}")
                    print(
                        f"🔍 DEBUG - Search results keys: {list(search_results.keys()) if isinstance(search_results, dict) else 'Not a dict'}")

                    # Check if we need Google Search fallback
                    # Handle both dict and list return types from search service
                    if isinstance(search_results, dict):
                        local_books = search_results.get("books", [])
                        print(
                            f"🔍 DEBUG - Search results is dict, extracted books from 'books' key")
                    elif isinstance(search_results, list):
                        local_books = search_results
                        print(
                            f"🔍 DEBUG - Search results is list, using directly as books")
                    else:
                        local_books = []
                        print(
                            f"🔍 DEBUG - Search results is unexpected type: {type(search_results)}, using empty list")

                    print(
                        f"🔍 DEBUG - Extracted local_books, count: {len(local_books)}")
                    logger.info(
                        f"🔍 Local search found {len(local_books)} books")
                    logger.info(
                        f"🔍 Local books sample: {local_books[:1] if local_books else 'No books'}")

                    # Debug: check the structure of local_books
                    if local_books:
                        logger.info(
                            f"🔍 First book type: {type(local_books[0])}")
                        logger.info(
                            f"🔍 First book structure: {local_books[0] if local_books else 'Empty'}")
                        print(
                            f"🔍 DEBUG - First book type: {type(local_books[0])}")
                        print(
                            f"🔍 DEBUG - First book structure: {local_books[0]}")

                    # Handle different data structures safely
                    similarity_scores = []
                    print(
                        f"🔍 DEBUG - Processing {len(local_books)} books for similarity scores")

                    for i, book in enumerate(local_books):
                        try:
                            if isinstance(book, dict):
                                score = book.get("similarity_score", 0)
                                similarity_scores.append(score)
                                print(
                                    f"🔍 DEBUG - Book {i+1} (dict): similarity_score = {score}")
                            elif isinstance(book, (list, tuple)) and len(book) > 0:
                                # If book is a list/tuple, try to find similarity score at common positions
                                # This is a fallback - the actual structure should be determined from the search service
                                similarity_scores.append(0.5)  # Default score
                                print(
                                    f"🔍 DEBUG - Book {i+1} (list/tuple): using default score = 0.5")
                                print(f"🔍 DEBUG - Book {i+1} content: {book}")
                            else:
                                logger.warning(
                                    f"🔍 Unexpected book structure: {type(book)} - {book}")
                                print(
                                    f"🔍 DEBUG - Book {i+1} (unexpected): type = {type(book)}, content = {book}")
                                similarity_scores.append(0.0)
                        except Exception as book_error:
                            logger.error(
                                f"🔍 Error processing book {i+1}: {book_error}")
                            print(f"🔍 DEBUG ERROR - Book {i+1}: {book_error}")
                            similarity_scores.append(0.0)

                    max_similarity = max(
                        similarity_scores) if similarity_scores else 0
                    print(f"🔍 DEBUG - Similarity scores: {similarity_scores}")
                    print(f"🔍 DEBUG - Max similarity: {max_similarity}")

                    fallback_used = False
                    sources = ["semantic_local"]
                    combined_results = {"books": local_books}

                    print(
                        f"🔍 DEBUG - Combined results created with {len(combined_results.get('books', []))} books")
                    logger.info(
                        f"🔍 Combined results initialized with {len(combined_results.get('books', []))} books")

                    # AUTO FALLBACK LOGIC - More aggressive fallback to Google Search
                    # Trigger fallback if: similarity < 0.80 OR too few results (< 3) OR no results at all
                    # This ensures better coverage for queries not well represented in local DB
                    should_use_fallback = (
                        max_similarity < 0.80 or len(local_books) < 3)

                    # Special cases that always trigger Google fallback
                    query_lower = latest_user_message.lower()
                    is_vietnamese_specific = any(term in query_lower for term in [
                                                 "xuân quỳnh", "hồ chí minh", "tố hữu", "chế lan viên", "vietnamese", "việt nam", "nguyễn nhật ánh", "mắt biếc"])
                    is_specific_book = any(term in query_lower for term in [
                                           "mắt biếc", "harry potter", "game of thrones", "lord of the rings"])

                    if is_vietnamese_specific or is_specific_book:
                        should_use_fallback = True
                        logger.info(
                            f"🔍 Special query detected (Vietnamese: {is_vietnamese_specific}, Specific book: {is_specific_book}), forcing Google fallback")

                    if should_use_fallback:
                        print(
                            f"� AUTO FALLBACK TRIGGERED: max_similarity={max_similarity:.3f}, local_books={len(local_books)}, vietnamese={is_vietnamese_specific}, specific_book={is_specific_book}")
                        logger.info(
                            f"🚀 AUTO GOOGLE FALLBACK: max_similarity={max_similarity:.3f}, local_books_count={len(local_books)}, vietnamese_specific={is_vietnamese_specific}, specific_book={is_specific_book}")

                        try:
                            # Check if Google API keys are configured
                            if hasattr(settings, 'GOOGLE_API_KEY') and hasattr(settings, 'GOOGLE_CSE_ID'):
                                # Determine the search query based on which tool was used
                                fallback_search_query = None
                                if function_name == "semantic_search_books":
                                    fallback_search_query = search_query
                                elif function_name == "hybrid_search_books":
                                    fallback_search_query = semantic_query
                                else:
                                    fallback_search_query = latest_user_message

                                # Enhance query for Google Search
                                enhanced_query = self._enhance_search_query_for_google(
                                    fallback_search_query)
                                google_results = await self._google_search_books(enhanced_query)

                                if google_results.get("success"):
                                    # Add Google results directly to combined results including book links
                                    combined_results = {
                                        "books": local_books,
                                        "local_count": len(local_books),
                                        "google_search_results": google_results.get("google_search_results", ""),
                                        "scraped_content": google_results.get("scraped_content", []),
                                        # Add book links to results
                                        "book_links": google_results.get("book_links", [])
                                    }

                                    fallback_used = True
                                    sources = [
                                        "semantic_local", "google_search"]
                                    logger.info(
                                        f"✅ Google Search fallback executed successfully with {len(google_results.get('book_links', []))} book links")
                                else:
                                    logger.warning(
                                        "❌ Google Search fallback failed")
                            else:
                                logger.warning(
                                    "⚠️ Google API credentials not configured, skipping fallback")
                        except Exception as fallback_error:
                            logger.error(
                                f"❌ Google Search fallback error: {fallback_error}")

                    # Append tool call from before response
                    payloadMessages.append({
                        "role": "assistant",
                        "tool_calls": response.choices[0].message.tool_calls
                    })

                    # For search queries, use combined_results
                    print(f"🔍 DEBUG - zzzz", combined_results.get("scraped_content",
                          "No google search results"))
                    tool_content = combined_results

                    payloadMessages.append({
                        "role": "tool",
                        "tool_call_id": response.choices[0].message.tool_calls[0].id,
                        "content": json.dumps(tool_content)
                    })
                    print(
                        f"🔍 DEBUG - Making second LLM call with {len(payloadMessages)} messages")
                    logger.info(f"🔍 Making second LLM call with tool results")

                    # Add special instructions based on query type
                    if query_type == "vague":
                        # Check if the query is specific enough despite being classified as vague
                        is_specific_enough = query_analysis.get(
                            "is_specific_enough", False)

                        if not is_specific_enough:
                            # For truly vague queries, personalize based on user if possible
                            try:
                                vague_response = await self._handle_vague_query(user_id, latest_user_message)
                                if vague_response.get("success") and vague_response.get("content"):
                                    payloadMessages.append({
                                        "role": "system",
                                        "content": f"The user's query is vague. Use this personalized response: {vague_response.get('content')}"
                                    })
                            except Exception as vague_error:
                                logger.error(
                                    f"Error handling vague query: {vague_error}")
                        else:
                            # Query is actually specific enough despite being classified as "vague" type
                            payloadMessages.append({
                                "role": "system",
                                "content": "Although this query has a vague classification, it contains specific enough information to provide direct recommendations without asking clarification questions. Provide recommendations based on the search results."
                            })

                    # baseURL = "http://localhost:3000/" if function_name == "google_search_books" else None
                    # print(f"🔍 DEBUG - Second LLM call base_url: {baseURL}")
                    import time
                    with open(f"debug_second_llm_paylooad{time.time()}.json", "w", encoding="utf-8") as debug_file:
                        json.dump(payloadMessages, debug_file,
                                  ensure_ascii=False, indent=4, default=str)

                    response = completion(
                        model="gemini/gemini-2.0-flash",
                        messages=payloadMessages,
                        tools=tools,
                        tool_choice="auto",
                    )

                    # print(f"🔍 DEBUG - Second LLM call completed",response.r)

                    # Debug the response content
                    print(f"🔍 DEBUG - Response type: {type(response)}")
                    print(
                        f"🔍 DEBUG - Response choices: {len(response.choices) if hasattr(response, 'choices') else 'No choices'}")
                    if hasattr(response, 'choices') and len(response.choices) > 0:
                        message = response.choices[0].message
                        print(f"🔍 DEBUG - Message content: {message.content}")
                        print(
                            f"🔍 DEBUG - Message content type: {type(message.content)}")
                        print(
                            f"🔍 DEBUG - Message content length: {len(message.content) if message.content else 'None/0'}")

                    # Extract response content from the main response first
                    response_content = None
                    if hasattr(response, 'choices') and len(response.choices) > 0:
                        response_content = response.choices[0].message.content

                    print(
                        f"🔍 DEBUG - Initial response content extracted: {bool(response_content)}")

                    # Log final results based on query type
                    # For regular searches, use combined_results
                    final_books = combined_results.get("books", [])
                    print(
                        f"🔍 DEBUG - Final response ready with {len(final_books)} books")

                    # If Google search was used, add special prompt to help LLM handle the raw data
                    if fallback_used and "google_search_results" in combined_results:
                        # Only make additional call if we have valid response content from the first call
                        if response_content:
                            payloadMessages.append({
                                "role": "system",
                                "content": """You're now receiving raw Google search results and scraped web content 
                                because the local database didn't have sufficient information about the user's query. 
                                Please extract relevant book information from these results and format it for the user. 
                                Focus especially on finding books by the specific author or matching the specific criteria 
                                in the user's query. If you can identify book titles, authors, and descriptions from the search results,
                                present them in a clear, structured format. Include both local database results and any additional 
                                information found from web search."""
                            })

                            # Make an additional call with the enhanced instructions for Google results
                            additional_response = completion(
                                model="gemini/gemini-2.0-flash",
                                messages=payloadMessages,
                                tools=tools,
                                tool_choice="auto"
                            )

                            # Only use the additional response if it has content, otherwise keep the original
                            if (hasattr(additional_response, 'choices') and
                                len(additional_response.choices) > 0 and
                                    additional_response.choices[0].message.content):
                                response_content = additional_response.choices[0].message.content
                                print(
                                    f"🔍 DEBUG - Using additional response content: {bool(response_content)}")
                            else:
                                print(
                                    f"🔍 DEBUG - Additional response empty, keeping original response")

                            logger.info(
                                f"🔍 Made additional LLM call to process Google search results")
                            print(
                                f"🔍 DEBUG - Made additional LLM call for Google search processing")
                        else:
                            print(
                                f"🔍 DEBUG - No initial response content, skipping additional Google call")

                    # For Google search results, we use a different logging message
                    if fallback_used:
                        logger.info(
                            f"📚 Book search with Google fallback prepared")
                    else:
                        logger.info(
                            f"📚 Final combined results: {len(final_books)} books")
                        logger.info(
                            f"📚 Sample book: {final_books[0] if final_books else 'No books'}")

                    # Final check for response content
                    if not response_content:
                        print(
                            f"🔍 DEBUG ERROR - No response content found, using fallback")
                        response_content = "Xin lỗi, tôi không thể tạo phản hồi phù hợp lúc này. Vui lòng thử lại."

                    # Determine search query based on which tool was used
                    result_search_query = None
                    if function_name == "semantic_search_books":
                        result_search_query = search_query  # From semantic search
                    elif function_name == "hybrid_search_books":
                        result_search_query = semantic_query  # From hybrid search

                    # For follow-up actions, modify the response
                    if is_follow_up:
                        # Prepend a context message if this is a follow-up action
                        context_msg = "Dựa trên xác nhận của bạn, đây là kết quả tìm kiếm cụ thể hơn:\n\n"
                        response_content = context_msg + response_content

                    # Prepare return context
                    return_context = {
                        "success": True,
                        "response": response_content,
                        "context_books": combined_results.get("books", []),
                        "query_type": query_type,
                        "search_query": result_search_query,
                        "fallback_used": fallback_used,
                        "sources": sources,
                        "max_local_similarity": max_similarity,
                        "filters_applied": filters if function_name == "hybrid_search_books" else None,
                        "is_follow_up": is_follow_up
                    }

                    # Add Google search specific data if available
                    if fallback_used and "google_search_results" in combined_results:
                        return_context["google_search_results"] = combined_results.get(
                            "google_search_results", "")
                        # We don't include the full scraped content to save space

                    return return_context
                else:
                    # No tool call was made - likely a conversation or greeting
                    response_content = response.choices[0].message.content if (hasattr(response, 'choices') and len(
                        response.choices) > 0 and response.choices[0].message.content) else "Xin lỗi, tôi không thể tạo phản hồi lúc này."

                    if is_follow_up:
                        # Prepend a context message if this is a follow-up action
                        context_msg = "Dựa trên xác nhận của bạn, tôi hiểu rằng bạn muốn thông tin chi tiết hơn:\n\n"
                        response_content = context_msg + response_content

                    return {
                        "success": True,
                        "response": response_content,
                        "context_books": [],
                        "query_type": query_type,  # Include the classified query type
                        "search_query": None,
                        "filters_applied": None,
                        "is_follow_up": is_follow_up
                    }
        except Exception as e:
            traceback.print_exc()
            logger.error(f"❌ Error in bot response generation: {e}")

            # Add query type if available
            error_response = {
                "success": False,
                "error": str(e)
            }

            # Include query type if we managed to classify it
            try:
                if 'query_type' in locals() and query_type:
                    error_response["query_type"] = query_type
            except:
                pass

            return error_response
        finally:
            print(f"🔍 DEBUG - Closing database connection")
            conn.close()

