from __future__ import annotations

from typing import Annotated, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import HTMLResponse
from camp_match.modules.payment.adapters.api import dependencies
from camp_match.modules.payment.application.ports.outbound import PaymentAttemptRepository

router = APIRouter(prefix="/api/v1/payments", tags=["Payments"])

@router.get("/callback-status", response_class=HTMLResponse)
async def payment_callback_page(
    reference: Annotated[str, Query(description="Payment attempt reference or provider reference")],
    attempt_repo: Annotated[Any, Depends(dependencies.get_payment_attempt_repo)],
) -> str:
    """Part F / callback handler: Verifies payment status and returns an HTML confirmation page."""
    attempt = await attempt_repo.get_by_provider_reference(reference)
    if not attempt:
        # Try lookup by id if reference starts with cm-
        if reference.startswith("cm-"):
            try:
                from camp_match.shared_kernel.domain.identifiers import EntityId
                attempt_id_str = reference[3:]
                attempt = await attempt_repo.get_by_id(EntityId(attempt_id_str))
            except Exception:
                pass

    status_str = attempt.status.value if attempt else "NOT_FOUND"
    
    color = "#2e7d32" if status_str == "SUCCEEDED" else "#d32f2f" if status_str == "FAILED" else "#ed6c02"
    
    html_content = f"""
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <title>Camp Match - Payment Confirmation</title>
        <style>
            body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #f5f5f5; margin: 0; padding: 40px; display: flex; justify-content: center; align-items: center; height: 100vh; }}
            .card {{ background: white; padding: 40px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.1); width: 100%; max-width: 400px; text-align: center; }}
            h1 {{ color: #333; font-size: 24px; margin-bottom: 10px; }}
            .status {{ font-size: 18px; font-weight: bold; color: {color}; margin: 20px 0; padding: 10px; border-radius: 4px; background: #f9f9f9; }}
            p {{ color: #666; font-size: 14px; line-height: 1.5; }}
            .ref {{ font-family: monospace; background: #eee; padding: 2px 6px; border-radius: 4px; }}
        </style>
    </head>
    <body>
        <div class="card">
            <h1>Payment Status</h1>
            <p>Reference: <span class="ref">{reference}</span></p>
            <div class="status">{status_str}</div>
            <p>
                { "Your payment was successful and your booking is confirmed." if status_str == "SUCCEEDED" else "Your payment is currently being processed or pending verification." if status_str in ("INITIATED", "PENDING") else "Payment verification failed or was not found." }
            </p>
        </div>
    </body>
    </html>
    """
    return html_content
