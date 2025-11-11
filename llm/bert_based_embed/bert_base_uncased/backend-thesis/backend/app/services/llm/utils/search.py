import asyncio
from typing import Any, Dict, List, Optional
from langchain_core.utils import get_from_dict_or_env
from pydantic import BaseModel, ConfigDict, model_validator
from bs4 import BeautifulSoup
import aiohttp


class GoogleSearchAPIWrapper(BaseModel):
    search_engine: Any = None
    google_api_key: Optional[str] = None
    google_cse_id: Optional[str] = None
    k: int = 10
    siterestrict: bool = False

    model_config = ConfigDict(extra="forbid")

    def _google_search_results(self, search_term: str, **kwargs: Any) -> List[dict]:
        cse = self.search_engine.cse()
        if self.siterestrict:
            cse = cse.siterestrict()
        res = cse.list(q=search_term, cx=self.google_cse_id, **kwargs).execute()
        return res.get("items", [])

    @model_validator(mode="before")
    @classmethod
    def validate_environment(cls, values: Dict) -> Any:
        google_api_key = get_from_dict_or_env(values, "google_api_key", "GOOGLE_API_KEY")
        values["google_api_key"] = google_api_key

        google_cse_id = get_from_dict_or_env(values, "google_cse_id", "GOOGLE_CSE_ID")
        values["google_cse_id"] = google_cse_id

        try:
            from googleapiclient.discovery import build
        except ImportError:
            raise ImportError(
                "google-api-python-client is not installed. "
                "Please install it with `pip install langchain-google-community`"
            )

        service = build("customsearch", "v1", developerKey=google_api_key)
        values["search_engine"] = service
        return values

    def run(self, query: str) -> List[Dict]:
        results = self._google_search_results(query, num=self.k)
        if not results:
            return [{"Result": "No good Google Search Result was found"}]
        return [
            {
                "title": r.get("title"),
                "link": r.get("link"),
                "snippet": r.get("snippet", "")
            }
            for r in results
        ]

    def results(
        self,
        query: str,
        num_results: int,
        search_params: Optional[Dict[str, str]] = None,
    ) -> List[Dict]:
        results = self._google_search_results(query, num=num_results, **(search_params or {}))
        if not results:
            return [{"Result": "No good Google Search Result was found"}]
        return [
            {
                "title": r.get("title"),
                "link": r.get("link"),
                "snippet": r.get("snippet", "")
            }
            for r in results
        ]

    async def scrape_content(self, session: aiohttp.ClientSession, link: str) -> str:
        try:
            async with session.get(link, timeout=10) as resp:
                text = await resp.text(errors="ignore")
                soup = BeautifulSoup(text, "html.parser")
                return soup.body.get_text(separator="\n", strip=True)[:4000] if soup.body else ""
        except Exception as e:
            print(f"Error scraping {link}: {e}")
            return ""

    async def scrape_contents(self, links: List[str]) -> List[str]:
        async with aiohttp.ClientSession() as session:
            tasks = [self.scrape_content(session, link) for link in links]
            return await asyncio.gather(*tasks)

    async def results_with_scraping(self, query: str, num_results: int) -> List[Dict]:
        metadata_results = self.results(query, num_results)
        links = [r["link"] for r in metadata_results if "link" in r]
        contents = await self.scrape_contents(links)
        for r, c in zip(metadata_results, contents):
            r["content"] = c
        return metadata_results
