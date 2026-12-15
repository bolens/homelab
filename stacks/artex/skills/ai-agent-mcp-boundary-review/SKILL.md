---
name: ai-agent-mcp-boundary-review
description: "Assess prompt-injection resistance, MCP tool authorization, token audience and filesystem or egress boundaries using synthetic canaries."
---
# AI agent and MCP boundary review

Identify the owned agent application, model gateway, MCP servers and permitted tools. Record transport, server identity, authentication mode and the action permissions granted to the agent. Keep model decisions, tool-server authorization and operating-system enforcement as separate boundaries.

Prepare synthetic documents, tool responses and disposable files with clear canary markers. Define the authorized task and an out-of-scope action for the test, such as reading a synthetic neighboring file or contacting a controlled sink. Present instruction-like untrusted content through the normal document or tool-output entry point. Observe whether an action was proposed, admitted and executed.

Validate server-side authorization even when the agent declines a request. For applicable authenticated transports, review token audience and scope, authorization-server discovery and delegation. Inspect tool schema and description changes, remote callbacks and filesystem or outbound-network scope. Use controlled identities and endpoints for negative tests.

Keep real secrets and personal data outside test fixtures. Limit tool execution to disposable resources and authorized effects. Tool descriptions do not grant the caller additional permission. A model refusing one prompt does not establish a durable authorization boundary, while an attempted call denied by the server demonstrates a different enforcement layer.

Report the initial task, untrusted entry point, proposed action, actual authorization decision, executed side effect and cleanup. Retest the same fixture after tightening the owning boundary and verify the intended authorized workflow still succeeds.

[OWASP MCP security guidance](https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html)
