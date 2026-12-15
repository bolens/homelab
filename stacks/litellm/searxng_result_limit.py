"""Enforce the requested result count for the searxng-web connector."""

from litellm.integrations.custom_logger import CustomLogger
from litellm.llms.base_llm.search.transformation import SearchResponse


class SearXNGResultLimit(CustomLogger):
    async def async_post_call_success_hook(self, data, user_api_key_dict, response):
        tool = data.get("search_tool_name") or data.get("model")
        if tool != "searxng-web" or not isinstance(response, SearchResponse):
            return None

        # The search endpoint defaults to ten. SearXNG returns pages of ranked results.
        try:
            limit = int(data.get("max_results") or 10)
        except (ValueError, TypeError):
            limit = 10
        if limit < 1:
            limit = 10
        return response.model_copy(update={"results": response.results[:limit]})


handler = SearXNGResultLimit()
