"""
Exercise 4: Multi-Agent Research Pipeline

Demonstrates:
- Coordinator agent that decomposes a topic and spawns subagents in parallel
- Subagents receive full context explicitly (no auto-inheritance)
- Structured output with provenance: {claim, evidence, source_url, pub_date}
- Error propagation: {failure_type, attempted_query, partial_results, alternatives}
- Conflicting sources preserved with annotation (not silently resolved)
"""

import json
import os
import anthropic

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
MODEL = "claude-sonnet-4-6"

# ---------------------------------------------------------------------------
# Subagent tool definitions (used by coordinator)
# ---------------------------------------------------------------------------

WEB_SEARCH_TOOL = {
    "name": "web_search_subagent",
    "description": (
        "Spawn a web search subagent to find recent information on a specific query. "
        "Returns a list of findings with source provenance, or a structured error if the search fails."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "The specific search query"},
            "focus": {"type": "string", "description": "What aspect to focus on (e.g. 'statistics', 'examples', 'risks')"}
        },
        "required": ["query", "focus"]
    }
}

DOCUMENT_ANALYSIS_TOOL = {
    "name": "document_analysis_subagent",
    "description": (
        "Spawn a document analysis subagent to deeply analyze a specific document or body of text. "
        "Returns structured findings with evidence and confidence."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "document_title": {"type": "string", "description": "Title or identifier of the document to analyze"},
            "analysis_question": {"type": "string", "description": "The specific question to answer about the document"}
        },
        "required": ["document_title", "analysis_question"]
    }
}

COORDINATOR_TOOLS = [WEB_SEARCH_TOOL, DOCUMENT_ANALYSIS_TOOL]

# ---------------------------------------------------------------------------
# Subagent implementations (separate Claude sessions, explicit context)
# ---------------------------------------------------------------------------

def run_web_search_subagent(query: str, focus: str, topic_context: str) -> dict:
    """
    Simulated web search subagent. Uses Claude to generate realistic findings.
    Context is passed explicitly — subagent has no knowledge of coordinator conversation.
    """
    system = (
        "You are a web research specialist. You simulate realistic web search results "
        "with proper provenance. For each finding, return structured JSON.\n\n"
        "IMPORTANT: You must return a JSON object (not markdown, not prose). "
        "If results conflict across sources, include BOTH values annotated with their sources. "
        "Do not arbitrarily pick one."
    )

    user_message = (
        f"Research context: {topic_context}\n\n"
        f"Search query: {query}\n"
        f"Focus area: {focus}\n\n"
        f"Return a JSON object with this exact structure:\n"
        f'{{"findings": [{{"claim": "...", "evidence": "...", "source_url": "https://...", "pub_date": "YYYY-MM-DD"}}], '
        f'"conflicts": [{{"topic": "...", "source_a": {{"value": "...", "url": "..."}}, "source_b": {{"value": "...", "url": "..."}}}}]}}\n\n'
        f"Include 2-4 findings. If any two sources disagree on a fact, add it to conflicts."
    )

    # Simulate ~15% chance of timeout to demonstrate error propagation
    import hashlib
    h = int(hashlib.md5(query.encode()).hexdigest(), 16)
    if h % 7 == 0:
        return {
            "failure_type": "timeout",
            "attempted_query": query,
            "partial_results": [],
            "alternatives": [
                f"Try narrowing query: '{query.split()[0]} {query.split()[-1]}'",
                f"Search for '{focus}' directly without context"
            ]
        }

    response = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=system,
        messages=[{"role": "user", "content": user_message}]
    )

    text = response.content[0].text.strip()
    # Extract JSON from possible markdown fence
    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {
            "failure_type": "parse_error",
            "attempted_query": query,
            "partial_results": [{"claim": text[:200], "evidence": "raw", "source_url": None, "pub_date": None}],
            "alternatives": ["Retry with more constrained output format"]
        }


def run_document_analysis_subagent(document_title: str, analysis_question: str, topic_context: str) -> dict:
    """
    Document analysis subagent. Context passed explicitly.
    """
    system = (
        "You are a document analysis specialist. Analyze documents and extract "
        "structured findings with supporting evidence. Return only JSON."
    )

    user_message = (
        f"Research context: {topic_context}\n\n"
        f"Document to analyze: {document_title}\n"
        f"Analysis question: {analysis_question}\n\n"
        f"Return JSON:\n"
        f'{{"findings": [{{"claim": "...", "evidence": "...", "source_url": "https://...", "pub_date": "YYYY-MM-DD"}}], '
        f'"document_summary": "...", "confidence": 0.0}}'
    )

    response = client.messages.create(
        model=MODEL,
        max_tokens=1500,
        system=system,
        messages=[{"role": "user", "content": user_message}]
    )

    text = response.content[0].text.strip()
    if "```" in text:
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return {
            "failure_type": "parse_error",
            "attempted_query": analysis_question,
            "partial_results": [],
            "alternatives": ["Retry with simpler document"]
        }


# ---------------------------------------------------------------------------
# Tool dispatcher
# ---------------------------------------------------------------------------

def execute_coordinator_tool(tool_name: str, tool_input: dict, topic_context: str) -> str:
    print(f"  [subagent] Executing {tool_name}({json.dumps(tool_input)})")

    if tool_name == "web_search_subagent":
        result = run_web_search_subagent(
            query=tool_input["query"],
            focus=tool_input["focus"],
            topic_context=topic_context
        )
    elif tool_name == "document_analysis_subagent":
        result = run_document_analysis_subagent(
            document_title=tool_input["document_title"],
            analysis_question=tool_input["analysis_question"],
            topic_context=topic_context
        )
    else:
        result = {"failure_type": "unknown_tool", "tool": tool_name, "partial_results": [], "alternatives": []}

    if "failure_type" in result:
        print(f"  [subagent] {tool_name} failed: {result['failure_type']}")
    else:
        finding_count = len(result.get("findings", []))
        conflict_count = len(result.get("conflicts", []))
        print(f"  [subagent] {tool_name} returned {finding_count} findings, {conflict_count} conflicts")

    return json.dumps(result)


# ---------------------------------------------------------------------------
# Coordinator agentic loop
# ---------------------------------------------------------------------------

COORDINATOR_SYSTEM = """You are a research coordinator. Your job is to:
1. Decompose the research topic into parallel sub-queries
2. Spawn web_search_subagent and document_analysis_subagent tools IN PARALLEL (multiple tool calls in a single response)
3. Synthesize all findings into a final report

IMPORTANT RULES:
- Always spawn at least 2 subagent tool calls in your FIRST response (to demonstrate parallel execution)
- When a subagent returns a "failure_type" error, note the failure in your report but continue with available results
- When sources CONFLICT on a value, preserve BOTH values with source attribution — do not pick one
- Structure your final synthesis with: Summary, Key Findings (with provenance), Conflicts Found, and Limitations

Format findings as: [Claim] — Source: [URL] ([Date])
Format conflicts as: CONFLICT: Source A says X (URL) vs Source B says Y (URL)
"""


def run_research_pipeline(topic: str) -> str:
    """Run the full coordinator + subagent pipeline."""
    print(f"\n=== Starting Research Pipeline ===")
    print(f"Topic: {topic}\n")

    messages = [{"role": "user", "content": f"Research this topic thoroughly: {topic}"}]

    while True:
        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=COORDINATOR_SYSTEM,
            tools=COORDINATOR_TOOLS,
            messages=messages
        )

        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            # Extract final text response
            final = next((b.text for b in response.content if hasattr(b, "text")), "")
            return final

        if response.stop_reason == "tool_use":
            tool_blocks = [b for b in response.content if b.type == "tool_use"]
            print(f"\n[coordinator] Spawning {len(tool_blocks)} subagent(s) in parallel...")

            # Execute all tool calls (parallel in real deployment; sequential here for simplicity)
            tool_results = []
            for block in tool_blocks:
                result_str = execute_coordinator_tool(block.name, block.input, topic)
                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result_str
                })

            messages.append({"role": "user", "content": tool_results})
            print(f"[coordinator] All subagents complete, feeding results back...")

        else:
            print(f"[coordinator] Unexpected stop_reason: {response.stop_reason}")
            break

    return "Pipeline ended unexpectedly."


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    topic = "The adoption of large language models in enterprise software development: current state, productivity impacts, and risks"

    report = run_research_pipeline(topic)

    print("\n" + "="*60)
    print("FINAL RESEARCH REPORT")
    print("="*60)
    print(report)


if __name__ == "__main__":
    main()
