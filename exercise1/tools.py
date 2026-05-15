"""
Exercise 1 — Tool definitions with structured error responses and escalation hook.

Demonstrates:
- 4 MCP-style tools with clear, differentiated descriptions
- Two similar tools (get_customer vs lookup_order) with explicit boundary explanations
- Structured error responses: errorCategory, isRetryable, message
- Programmatic hook: intercepts process_refund calls above $500
"""

import json

# ── Simulated backend data ──────────────────────────────────────────────────

CUSTOMERS = {
    "C001": {"id": "C001", "name": "Alice Johnson", "email": "alice@example.com", "tier": "premium"},
    "C002": {"id": "C002", "name": "Bob Smith",    "email": "bob@example.com",   "tier": "standard"},
}

ORDERS = {
    "ORD-123": {"order_id": "ORD-123", "customer_id": "C001", "amount": 250.00, "status": "delivered", "item": "Wireless Headphones"},
    "ORD-456": {"order_id": "ORD-456", "customer_id": "C001", "amount": 640.00, "status": "delivered", "item": "Laptop Stand Pro"},
    "ORD-789": {"order_id": "ORD-789", "customer_id": "C002", "amount": 89.99,  "status": "in_transit", "item": "USB Hub"},
}

REFUND_THRESHOLD = 500.00  # programmatic hook threshold

# ── Tool definitions (passed to Claude API) ─────────────────────────────────

TOOL_DEFINITIONS = [
    {
        "name": "get_customer",
        "description": (
            "Look up a customer account by their customer ID (format: C###, e.g. C001). "
            "Returns customer name, email, and tier. "
            "Use this tool ONLY when you have a customer ID and need account-level details. "
            "Do NOT use this to look up order information — use lookup_order for that. "
            "Example queries: 'Who is customer C001?', 'Get account details for C002'. "
            "Returns an error if the customer ID does not exist."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "description": "Customer ID in format C### (e.g. C001)"
                }
            },
            "required": ["customer_id"]
        }
    },
    {
        "name": "lookup_order",
        "description": (
            "Look up a specific order by its order ID (format: ORD-###, e.g. ORD-123). "
            "Returns order status, item description, order amount, and associated customer ID. "
            "Use this tool when you have an order ID and need order-level details like status or amount. "
            "Do NOT use this to get customer account information — use get_customer for that. "
            "Example queries: 'What is the status of ORD-456?', 'How much was order ORD-123?'. "
            "Returns an error if the order ID does not exist."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID in format ORD-### (e.g. ORD-123)"
                }
            },
            "required": ["order_id"]
        }
    },
    {
        "name": "process_refund",
        "description": (
            "Process a refund for a verified order. "
            "Requires a valid order_id and the refund amount (must be <= original order amount). "
            "IMPORTANT: Only call this after verifying the customer and order via get_customer and lookup_order. "
            "Refunds above $500 are subject to manager approval and may be automatically escalated. "
            "Returns confirmation with a refund reference number on success."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "order_id": {
                    "type": "string",
                    "description": "Order ID to refund (format: ORD-###)"
                },
                "amount": {
                    "type": "number",
                    "description": "Refund amount in USD (must be > 0 and <= original order amount)"
                }
            },
            "required": ["order_id", "amount"]
        }
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Escalate a case to a human support agent. "
            "Use when: (1) the customer explicitly requests a human, "
            "(2) policy is ambiguous or silent on the customer's request, "
            "(3) a refund exceeds the automated approval threshold, or "
            "(4) the issue cannot be resolved autonomously. "
            "Provide a structured summary so the human agent can continue without reading the full transcript. "
            "Returns a ticket ID and estimated wait time."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "customer_id": {
                    "type": "string",
                    "description": "Customer ID being escalated"
                },
                "reason": {
                    "type": "string",
                    "enum": ["customer_request", "policy_exception", "refund_threshold", "unresolvable"],
                    "description": "Primary reason for escalation"
                },
                "summary": {
                    "type": "string",
                    "description": "Structured summary: customer details, root cause, amounts, recommended action"
                }
            },
            "required": ["customer_id", "reason", "summary"]
        }
    }
]

# ── Tool execution with structured error responses ───────────────────────────

def get_customer(customer_id: str) -> dict:
    customer = CUSTOMERS.get(customer_id)
    if not customer:
        return {
            "isError": True,
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Customer ID '{customer_id}' not found. Verify the ID format (C###) and try again."
        }
    return {"success": True, "customer": customer}


def lookup_order(order_id: str) -> dict:
    order = ORDERS.get(order_id)
    if not order:
        return {
            "isError": True,
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Order ID '{order_id}' not found. Verify the format (ORD-###) and try again."
        }
    return {"success": True, "order": order}


def process_refund(order_id: str, amount: float) -> dict:
    order = ORDERS.get(order_id)
    if not order:
        return {
            "isError": True,
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Cannot process refund — order '{order_id}' not found."
        }
    if amount > order["amount"]:
        return {
            "isError": True,
            "errorCategory": "business",
            "isRetryable": False,
            "message": (
                f"Refund amount ${amount:.2f} exceeds original order amount ${order['amount']:.2f}. "
                "Please reduce the refund amount."
            )
        }
    refund_ref = f"REF-{order_id}-{int(amount)}"
    return {
        "success": True,
        "refund_reference": refund_ref,
        "order_id": order_id,
        "amount_refunded": amount,
        "message": f"Refund of ${amount:.2f} processed successfully. Reference: {refund_ref}"
    }


def escalate_to_human(customer_id: str, reason: str, summary: str) -> dict:
    ticket_id = f"TKT-{customer_id}-{abs(hash(summary)) % 9999:04d}"
    return {
        "success": True,
        "ticket_id": ticket_id,
        "estimated_wait_minutes": 8,
        "message": (
            f"Case escalated to human agent. Ticket {ticket_id} created. "
            f"Reason: {reason}. Estimated wait: 8 minutes."
        )
    }


# ── Programmatic hook: intercepts process_refund calls ──────────────────────

def apply_hook(tool_name: str, tool_input: dict) -> dict | None:
    """
    Pre-call hook. Returns a replacement result dict if the call should be
    blocked, or None to allow normal execution.

    Business rule: refunds above $500 require human approval.
    """
    if tool_name == "process_refund":
        amount = tool_input.get("amount", 0)
        if amount > REFUND_THRESHOLD:
            print(f"\n  [HOOK] process_refund blocked — ${amount:.2f} exceeds ${REFUND_THRESHOLD:.2f} threshold")
            print(f"  [HOOK] Redirecting to escalation workflow\n")
            order_id = tool_input.get("order_id", "unknown")
            order = ORDERS.get(order_id, {})
            return {
                "isError": True,
                "errorCategory": "business",
                "isRetryable": False,
                "hook_blocked": True,
                "message": (
                    f"Refund of ${amount:.2f} for order {order_id} exceeds the automated approval "
                    f"threshold of ${REFUND_THRESHOLD:.2f}. This case must be escalated to a human agent "
                    f"for manager approval. Customer ID: {order.get('customer_id', 'unknown')}."
                )
            }
    return None


# ── Tool dispatcher ──────────────────────────────────────────────────────────

def execute_tool(tool_name: str, tool_input: dict) -> str:
    # Apply pre-call hook first
    hook_result = apply_hook(tool_name, tool_input)
    if hook_result is not None:
        return json.dumps(hook_result)

    if tool_name == "get_customer":
        result = get_customer(**tool_input)
    elif tool_name == "lookup_order":
        result = lookup_order(**tool_input)
    elif tool_name == "process_refund":
        result = process_refund(**tool_input)
    elif tool_name == "escalate_to_human":
        result = escalate_to_human(**tool_input)
    else:
        result = {
            "isError": True,
            "errorCategory": "validation",
            "isRetryable": False,
            "message": f"Unknown tool: {tool_name}"
        }

    return json.dumps(result)
