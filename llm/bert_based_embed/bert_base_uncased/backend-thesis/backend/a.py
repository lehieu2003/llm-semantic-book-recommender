from langchain_community.utilities import GoogleSearchAPIWrapper
if __name__ == "__main__":
    search = GoogleSearchAPIWrapper(
        google_api_key="AIzaSyBDCK25j17cq8XsEO2lcqfLV4vb3KegeGU",
        google_cse_id="b11b27716bfb545bb",
    )
    search_results = search.run("Nguyễn Nhật Ánh")
    # print("Search result google",search_results)