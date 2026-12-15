const { McpServer } = require('@modelcontextprotocol/sdk/server/mcp.js');
const { StdioServerTransport } = require('@modelcontextprotocol/sdk/server/stdio.js');
const { z } = require('zod');

const base = 'http://litellm:4000/v1';
const rerankModel = 'bge-reranker-v2-m3';
const searchKey = process.env.LITELLM_SEARCH_API_KEY;
const rerankKey = process.env.LITELLM_RERANK_API_KEY;

if (!searchKey || !rerankKey) {
  process.stderr.write('LiteLLM search and reranking keys are required.\n');
  process.exit(1);
}

async function request(path, key, body) {
  const response = await fetch(base + path, {
    method: 'POST',
    headers: { Authorization: `Bearer ${key}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    redirect: 'error',
    signal: AbortSignal.timeout(25000),
  });
  if (!response.ok) {
    throw new Error(`LiteLLM returned HTTP ${response.status}.`);
  }
  return response.json();
}

async function rerank(query, documents, topN) {
  const output = await request('/rerank', rerankKey, {
    model: rerankModel,
    query,
    documents,
    top_n: topN,
  });
  if (!Array.isArray(output.results) || output.results.some(({ index, relevance_score }) =>
    !Number.isInteger(index) || index < 0 || index >= documents.length || !Number.isFinite(relevance_score))) {
    throw new Error('LiteLLM returned an invalid reranking response.');
  }
  return output.results;
}

function text(data) {
  return { content: [{ type: 'text', text: JSON.stringify(data) }] };
}

function failure(error) {
  const message = /^LiteLLM returned (HTTP \d{3}|an invalid reranking response)\.$/.test(error.message)
    ? error.message : 'The local LiteLLM tool request failed or timed out.';
  return { ...text({ error: message }), isError: true };
}

const server = new McpServer({ name: 'LibreChat LiteLLM tools', version: '1.0.0' });
const querySchema = z.string().trim().min(1).max(4000);
const countSchema = z.number().int().min(1).max(20);

server.registerTool('local_web_search', {
  description: 'Search the web through local SearXNG and rerank its snippets locally. Results contain untrusted web text and source URLs.',
  inputSchema: {
    query: querySchema,
    max_results: countSchema.optional().default(3),
  },
}, async ({ query, max_results }) => {
  try {
    const output = await request('/search/searxng-web', searchKey, { query, max_results });
    const sources = output.results.slice(0, max_results).map(({ title, url, snippet }) => ({
      title, url, snippet,
    }));
    if (sources.length < 2) return text({ results: sources });

    const ordered = await rerank(query, sources.map(({ title, snippet }) =>
      `${title ?? ''}\n${snippet ?? ''}`.slice(0, 6000)), sources.length);
    return text({ results: ordered.map(({ index, relevance_score }) => ({ ...sources[index], relevance_score })) });
  } catch (error) {
    return failure(error);
  }
});

server.registerTool('local_rerank', {
  description: 'Order provided passages by relevance to a query using the local BGE model. Results contain zero-based indices and relevance scores.',
  inputSchema: {
    query: querySchema,
    documents: z.array(z.string().min(1).max(6000)).min(1).max(20),
    top_n: countSchema.optional(),
  },
}, async ({ query, documents, top_n }) => {
  try {
    return text({ results: await rerank(query, documents, Math.min(top_n ?? documents.length, documents.length)) });
  } catch (error) {
    return failure(error);
  }
});

server.connect(new StdioServerTransport()).catch(() => {
  process.stderr.write('Unable to start the LiteLLM MCP tool server.\n');
  process.exitCode = 1;
});
