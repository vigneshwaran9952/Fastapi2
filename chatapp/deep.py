"""
Deep Research Module
Performs live web searches and provides detailed responses with source URLs
"""

import asyncio
import httpx
import re
import time
from bs4 import BeautifulSoup
from serpapi.google_search import GoogleSearch
from deep_translator import GoogleTranslator
from random import uniform

class DeepResearchAgent:
    """Agent for conducting deep research using live web search"""
    
    def __init__(self, serpapi_key):
        self.serpapi_key = serpapi_key
    
    def extract_urls(self, text: str) -> list:
        """Extract URLs from text"""
        pattern = re.compile(r"http[s]?://[^\s'\"]+")
        return list(set(pattern.findall(text)))
    
    def search_google(self, query: str) -> list:
        """Search Google and return top 5 URLs"""
        if not self.serpapi_key:
            print("Deep Research Mode Failed: SERPAPI_KEY is missing.")
            return []
        
        try:
            search = GoogleSearch({
                "q": query,
                "api_key": self.serpapi_key,
                "num": 5
            })
            results = search.get_dict()
            urls = [r["link"] for r in results.get("organic_results", [])[:5]]
            return urls
        except Exception as e:
            print(f"Deep Research Search Error: {e}")
            return []

    async def scrape_urls(self, urls: list) -> str:
        """Scrape content from multiple URLs asynchronously"""
        headers = {"User-Agent": "Mozilla/5.0"}
        async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
            tasks = [self._fetch_and_parse(client, url, headers) for url in urls]
            results = await asyncio.gather(*tasks)
            text_dump = "\n\n".join([r for r in results if r])
        return text_dump

    async def _fetch_and_parse(self, client, url, headers):
        try:
            r = await client.get(url, headers=headers)
            if r.status_code == 200:
                soup = BeautifulSoup(r.text, "html.parser")
                for tag in soup(["script", "style", "nav", "footer", "iframe"]):
                    tag.decompose()
                text = soup.get_text(" ", strip=True)
                if len(text) > 500:
                    return f"\n--- SOURCE: {url} ---\n{text[:20000]}"
        except Exception as e:
            print(f"Error fetching {url}: {e}")
        return ""

    def translate_large_text(self, text, target_lang):
        """Helper to translate long research summaries in chunks"""
        try:
            translator = GoogleTranslator(source="en", target=target_lang)
            chunks = [text[i:i+4000] for i in range(0, len(text), 4000)]
            translated_chunks = [translator.translate(chunk) for chunk in chunks]
            return "\n".join(translated_chunks)
        except Exception as e:
            print(f"Translation chunk error: {e}")
            return text

    async def reframe_question(self, llm, country: str, sector: str, question: str) -> str:
        """Reframe user question for optimal web search"""
        prompt = f"""You need to create a focused search query for finding current, authoritative information.
Original question: "{question}"
Context: Looking for {country} {sector} sector information
Create a concise search query (3-8 words) that will find the most relevant, current compliance information.
Just return the search query, nothing else."""
        return safe_llm_invoke(llm, prompt)

    async def summarize(self, llm, raw_text_chunks: list, country: str, sector: str, urls: list) -> str:
        """Generate comprehensive research summary with natural flow"""
        url_list = "\n".join([f"{i+1}. {url}" for i, url in enumerate(urls[:5])])
        combined_summaries = "\n---\n".join(raw_text_chunks)
        
        prompt = f"""You're a compliance research expert who just finished researching current information about {country}'s {sector} sector.
You found information from these reliable sources:
{combined_summaries}
Now, synthesize this into a comprehensive, naturally flowing response.
1. Key finding
2. Context
3. Details
4. Implications
5. Expert perspective
6. Actionable insights
---
### 🌐 Sources Referenced:
{url_list}
Your comprehensive research summary:"""
        return safe_llm_invoke(llm, prompt)

    # FIXED: Correct indentation (under class) and added stm_context parameter
    async def process(self, llm, country: str, sector: str, question: str, language: str, lang_code: str, stm_context: list):
        """Main processing pipeline for deep research"""
        
        # Step 1: Reframe question for search
        reframed = await self.reframe_question(llm, country, sector, question)
        
        # Step 2: Search web
        urls = self.search_google(reframed)
        if not urls:
            return [], "I wasn't able to find current information on this topic.", ""
        
        # Step 3: Scrape content
        scraped_text = await self.scrape_urls(urls)
        if not scraped_text or len(scraped_text) < 500:
            return urls, "I found sources but couldn't extract enough detail.", ""
        
        # Step 4: Chunk and summarize
        chunks = [scraped_text[i:i+20000] for i in range(0, len(scraped_text), 20000)]
        english_summary = await self.summarize(llm, chunks, country, sector, urls)
        
        # Step 5: Translate if needed
        final_answer = english_summary
        if lang_code and lang_code != "en" and language.lower() != "english":
            try:
                if "### 🌐 Sources Referenced:" in english_summary:
                    parts = english_summary.split("### 🌐 Sources Referenced:")
                    main_content = parts[0]
                    sources_section = "### 🌐 Sources Referenced:" + parts[1]
                    translated_content = self.translate_large_text(main_content, lang_code)
                    final_answer = translated_content + "\n\n" + sources_section
                else:
                    final_answer = self.translate_large_text(english_summary, lang_code)
            except Exception as e:
                print(f"Deep Research translation error: {e}")
        
        return urls, final_answer, english_summary

def safe_llm_invoke(llm, prompt_text, retries=3):
    """Safe LLM invocation with retry logic"""
    for attempt in range(retries):
        try:
            result = llm.invoke(prompt_text)
            if result and hasattr(result, 'content') and result.content.strip():
                return result.content
        except Exception:
            if attempt < retries - 1:
                time.sleep(uniform(1.0, 2.5))
    return "Unable to generate a response."