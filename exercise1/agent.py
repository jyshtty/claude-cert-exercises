"""
Exercise 1 — Multi-Tool Agent with Escalation Logic

Demonstrates:
- Agentic loop: stop_reason "tool_use" continues, "end_turn" terminates
- Tool results appended to conversation history between iterations
- Structured error responses that guide recovery behavior
- Programmatic hook blocking process_refund > $500 and redirecting to escalation
- Multi-concern request decomposition and unified response synthesis

Run:
    ANTHROPIC_API_KEY=<key> python agent.py
"""

import os
import json
import anthropic
from tools import TOOL_DEFINITIONS, execute_tool

MODEL = "claude-sonnet-4-6"

SYSTEM_PROMPT = """You are a customer support agent for an e-commerce platform.
You have access to tools to look up customer accounts, orders, process refunds, and escalate cases.

Guidelines:
- Always verify the customer and order before processing a refund.
- For multi-issue requests, address each issue thoroughly before synthesizing a response.
- If a refund is blocked due to policy (hook), escalate to a human agent with a structured summary
  that includes: customer ID, order ID, requested refund amount, and reason for escalation.
- Be clear and empathetic in your responses.
"""


def run_agent(user_message: str) -> str:
    client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
    messages = [{"role": "user", "content": user_message}]

    print(f"\n{'='*60}")
    print(f"USER: {user_message}")
    print(f"{'='*60}\n")

    iteration = 0
    while True:
        iteration += 1
        print(f"--- Iteration {iteration} ---")

        response = client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        )

        print(f"stop_reason: {response.stop_reason}")

        # Append assistant response to history
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "end_turn":
            # Extract final text response
            final_text = next(
                (block.text for block in response.content if hasattr(block, "text")),
                "(no text response)"
            )
            print(f"\n{'='*60}")
            print(f"AGENT RESPONSE:\n{final_text}")
            print(f"{'='*60}\n")
            return final_text

        if response.stop_reason == "tool_use":
            tool_results = []
            for block in response.content:
                if block.type != "tool_use":
                    continue

                print(f"  Tool call: {block.name}({json.dumps(block.input)})")
                result_str = execute_tool(block.name, block.input)
                result = json.loads(result_str)
                print(f"  Tool result: {json.dumps(result, indent=2)}")

                tool_results.append({
                    "type": "tool_result",
                    "tool_use_id": block.id,
                    "content": result_str,
                })

            # Append all tool results to conversation history
            messages.append({"role": "user", "content": tool_results})
            continue

        # Unexpected stop reason
        print(f"Unexpected stop_reason: {response.stop_reason}")
        break

    return "(agent loop ended unexpectedly)"


if __name__ == "__main__":
    # Test case: multi-concern request with one refund below threshold ($250)
    # and one above threshold ($600) — hook should fire on the second one
    test_message = (
        "Hi, I have two issues with my recent orders. "
        "First, order ORD-123 arrived damaged and I'd like a full refund of $250. "
        "Second, order ORD-456 was the wrong item and I need a full refund of $640. "
        "My customer ID is C001."
    )

    run_agent(test_message)
