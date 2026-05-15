"""
Exercise 3: Structured Data Extraction Pipeline

Demonstrates:
- tool_use with JSON Schema for structured extraction
- Validation-retry loop (line items sum vs total)
- Few-shot examples in prompt
- Message Batches API for parallel processing
- Confidence scoring + human review routing
"""

import json
import os
import time
from pathlib import Path
import anthropic

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
MODEL = "claude-sonnet-4-6"

SAMPLE_DOCS_DIR = Path(__file__).parent / "sample_docs"

# ---------------------------------------------------------------------------
# Tool definition
# ---------------------------------------------------------------------------

EXTRACT_INVOICE_TOOL = {
    "name": "extract_invoice",
    "description": "Extract structured data from an invoice document.",
    "input_schema": {
        "type": "object",
        "properties": {
            "vendor_name": {
                "type": "string",
                "description": "Name of the vendor/supplier issuing the invoice"
            },
            "invoice_number": {
                "type": "string",
                "description": "Invoice or reference number"
            },
            "invoice_date": {
                "type": ["string", "null"],
                "description": "Date the invoice was issued (ISO 8601 preferred)"
            },
            "total_amount": {
                "type": "number",
                "description": "Total amount due including tax"
            },
            "subtotal": {
                "type": ["number", "null"],
                "description": "Pre-tax subtotal"
            },
            "tax_amount": {
                "type": ["number", "null"],
                "description": "Tax amount"
            },
            "payment_terms": {
                "type": ["string", "null"],
                "description": "Payment terms (e.g. 'Net 30'). Null if not specified."
            },
            "line_items": {
                "type": "array",
                "description": "Individual line items on the invoice",
                "items": {
                    "type": "object",
                    "properties": {
                        "description": {"type": "string"},
                        "amount": {"type": "number"}
                    },
                    "required": ["description", "amount"]
                }
            },
            "category": {
                "type": "string",
                "enum": ["services", "goods", "software", "other"],
                "description": "Primary category of goods/services"
            },
            "category_detail": {
                "type": ["string", "null"],
                "description": "Additional detail when category is 'other'"
            },
            "confidence": {
                "type": "number",
                "description": "Extraction confidence 0.0–1.0 based on document clarity"
            }
        },
        "required": [
            "vendor_name", "invoice_number", "total_amount",
            "line_items", "category", "confidence"
        ]
    }
}

# ---------------------------------------------------------------------------
# Few-shot examples embedded in system prompt
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are an invoice data extraction specialist. Extract structured invoice data using the extract_invoice tool.

Always call the extract_invoice tool — do not respond with plain text.

Rate your confidence (0.0–1.0) based on document clarity:
- 1.0: all fields present, unambiguous amounts
- 0.7–0.9: most fields present, minor formatting variations
- 0.5–0.7: some fields missing or amounts require inference
- <0.5: heavily ambiguous or incomplete

## Examples

### Example 1 — Standard invoice
Document: "INVOICE\\nVendor: Widgets Co\\nInv#: W-001\\nDate: 2024-01-10\\nItem: Widget A x10 @ $5: $50.00\\nItem: Widget B x2 @ $25: $50.00\\nSubtotal: $100.00\\nTax (10%): $10.00\\nTotal: $110.00\\nTerms: Net 30"
Extraction:
- vendor_name: "Widgets Co"
- invoice_number: "W-001"
- total_amount: 110.00
- line_items: [{"description": "Widget A x10", "amount": 50.00}, {"description": "Widget B x2", "amount": 50.00}]
- category: "goods"
- payment_terms: "Net 30"
- confidence: 0.98

### Example 2 — Services invoice, no payment terms
Document: "Receipt\\nFrom: Consulting LLC\\nRef: C-555\\nWork: Strategy session (2h @ $200): $400.00\\nTotal Due: $400.00"
Extraction:
- vendor_name: "Consulting LLC"
- invoice_number: "C-555"
- total_amount: 400.00
- line_items: [{"description": "Strategy session (2h)", "amount": 400.00}]
- category: "services"
- payment_terms: null
- confidence: 0.88
"""

# ---------------------------------------------------------------------------
# Single-document extraction with validation-retry
# ---------------------------------------------------------------------------

def extract_invoice(doc_text: str, doc_name: str, max_retries: int = 2) -> dict:
    """Extract invoice data with validation-retry loop."""
    messages = [{"role": "user", "content": f"Extract invoice data from this document:\n\n{doc_text}"}]
    validation_error = None

    for attempt in range(max_retries + 1):
        if validation_error:
            messages.append({
                "role": "user",
                "content": f"Your previous extraction had a validation error: {validation_error}. "
                           f"Please re-examine the document and correct the extraction."
            })

        response = client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system=SYSTEM_PROMPT,
            tools=[EXTRACT_INVOICE_TOOL],
            tool_choice={"type": "any"},
            messages=messages
        )

        tool_block = next((b for b in response.content if b.type == "tool_use"), None)
        if not tool_block:
            return {"error": "No tool call in response", "doc": doc_name}

        extracted = tool_block.input

        # Validation: line items sum should match subtotal (or total if no tax)
        validation_error = _validate_amounts(extracted)
        if not validation_error:
            print(f"  [{doc_name}] Extracted OK on attempt {attempt + 1} "
                  f"(confidence={extracted.get('confidence', '?')})")
            return extracted

        print(f"  [{doc_name}] Validation failed (attempt {attempt + 1}): {validation_error}")

        # Append assistant turn + tool result for retry context
        messages.append({"role": "assistant", "content": response.content})
        messages.append({
            "role": "user",
            "content": [{
                "type": "tool_result",
                "tool_use_id": tool_block.id,
                "content": json.dumps({"validation_error": validation_error})
            }]
        })

    print(f"  [{doc_name}] Returning best-effort result after {max_retries + 1} attempts")
    return extracted  # return last attempt even if validation failed


def _validate_amounts(data: dict) -> str | None:
    """Return error string if amounts don't reconcile, else None."""
    line_sum = sum(item.get("amount", 0) for item in data.get("line_items", []))
    if not line_sum:
        return None  # can't validate if no line items

    subtotal = data.get("subtotal")
    total = data.get("total_amount", 0)
    tax = data.get("tax_amount", 0) or 0

    # Check against subtotal if present
    target = subtotal if subtotal is not None else total
    tolerance = 0.02  # allow 2-cent rounding
    if abs(line_sum - target) > tolerance:
        return (f"Line items sum ${line_sum:.2f} does not match "
                f"{'subtotal' if subtotal is not None else 'total'} ${target:.2f}")

    # If subtotal present, verify subtotal + tax ≈ total
    if subtotal is not None and tax:
        expected_total = round(subtotal + tax, 2)
        if abs(expected_total - total) > tolerance:
            return (f"Subtotal ${subtotal:.2f} + tax ${tax:.2f} = ${expected_total:.2f} "
                    f"but total is ${total:.2f}")
    return None


# ---------------------------------------------------------------------------
# Human review routing
# ---------------------------------------------------------------------------

CONFIDENCE_THRESHOLD = 0.75

def route_for_review(result: dict, doc_name: str) -> str:
    confidence = result.get("confidence", 1.0)
    if "error" in result:
        return "error_queue"
    if confidence < CONFIDENCE_THRESHOLD:
        return "human_review_queue"
    return "approved"


# ---------------------------------------------------------------------------
# Batch processing via Message Batches API
# ---------------------------------------------------------------------------

def load_documents() -> dict[str, str]:
    docs = {}
    for path in sorted(SAMPLE_DOCS_DIR.glob("*.txt")):
        docs[path.stem] = path.read_text()
    return docs


def run_batch(docs: dict[str, str]) -> dict[str, dict]:
    """Submit all docs to Batches API and poll for results."""
    requests = []
    for doc_id, doc_text in docs.items():
        requests.append({
            "custom_id": doc_id,
            "params": {
                "model": MODEL,
                "max_tokens": 2048,
                "system": SYSTEM_PROMPT,
                "tools": [EXTRACT_INVOICE_TOOL],
                "tool_choice": {"type": "any"},
                "messages": [
                    {"role": "user", "content": f"Extract invoice data from this document:\n\n{doc_text}"}
                ]
            }
        })

    print(f"\nSubmitting batch of {len(requests)} documents...")
    batch = client.beta.messages.batches.create(requests=requests)
    print(f"Batch ID: {batch.id} | Status: {batch.processing_status}")

    # Poll until complete
    while batch.processing_status == "in_progress":
        time.sleep(3)
        batch = client.beta.messages.batches.retrieve(batch.id)
        print(f"  Polling... status={batch.processing_status}")

    print(f"Batch complete. Processing results...")
    results = {}
    for result in client.beta.messages.batches.results(batch.id):
        doc_id = result.custom_id
        if result.result.type == "succeeded":
            tool_block = next(
                (b for b in result.result.message.content if b.type == "tool_use"), None
            )
            if tool_block:
                results[doc_id] = tool_block.input
            else:
                results[doc_id] = {"error": "no_tool_call", "doc": doc_id}
        else:
            results[doc_id] = {
                "error": result.result.type,
                "doc": doc_id
            }
    return results


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main():
    docs = load_documents()
    print(f"Found {len(docs)} documents: {list(docs.keys())}")

    # --- Sequential extraction with validation-retry (shows retry loop) ---
    print("\n=== Sequential Extraction (with validation-retry) ===")
    sequential_results = {}
    for doc_id, doc_text in docs.items():
        print(f"\nProcessing {doc_id}...")
        result = extract_invoice(doc_text, doc_id)
        sequential_results[doc_id] = result

    print("\n--- Extraction Results ---")
    for doc_id, result in sequential_results.items():
        queue = route_for_review(result, doc_id)
        vendor = result.get("vendor_name", "ERROR")
        total = result.get("total_amount", "?")
        conf = result.get("confidence", "?")
        terms = result.get("payment_terms", "N/A")
        cat = result.get("category", "?")
        print(f"  {doc_id}: {vendor} | ${total} | terms={terms} | "
              f"category={cat} | confidence={conf} → [{queue}]")

    # --- Batch extraction (parallel, no retry loop) ---
    print("\n=== Batch Extraction (Message Batches API) ===")
    batch_results = run_batch(docs)

    print("\n--- Batch Results ---")
    for doc_id, result in batch_results.items():
        queue = route_for_review(result, doc_id)
        vendor = result.get("vendor_name", "ERROR")
        total = result.get("total_amount", "?")
        conf = result.get("confidence", "?")
        print(f"  {doc_id}: {vendor} | ${total} | confidence={conf} → [{queue}]")

    # --- Human review summary ---
    print("\n=== Review Queue Summary ===")
    for doc_id, result in sequential_results.items():
        queue = route_for_review(result, doc_id)
        if queue != "approved":
            print(f"  FLAGGED {doc_id}: queue={queue}, confidence={result.get('confidence', '?')}")
    print("Done.")


if __name__ == "__main__":
    main()
