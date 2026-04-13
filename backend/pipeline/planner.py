"""
Calls the LLM with structured output to produce a validated ReportPlan.
Retries once on validation failure.
"""

from __future__ import annotations

import json
import logging
from typing import Any

from openai import OpenAI
from pydantic import ValidationError

from .schema import ReportPlan

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """\
You are an expert data analyst and business presentation designer.
Your job is to analyze a dataset and a user's request, then produce a structured
JSON report plan for a polished business report.

RULES:
- Output ONLY valid JSON matching the provided schema. No markdown fences, no explanation.
- The first slide MUST be type "executive_summary".
- chart slides MUST reference column names that actually exist in the dataset.
- Keep insights concise (1–2 sentences each).
- Choose chart types that best suit the data (bar/horizontal_bar for categories,
  line for time series, pie for parts-of-whole with ≤ 6 categories, scatter for correlations).
- Limit to 3-10 slides total for an MVP business report.
- kpi_grid values should be formatted as strings (e.g. "$1.2M", "34%", "12,430").
"""

_USER_TEMPLATE = """\
## User Request
{user_prompt}

## Dataset Context
{data_context}

## JSON Schema for ReportPlan
{schema_json}

Produce the ReportPlan JSON now.
"""


def _get_schema_json() -> str:
    return json.dumps(ReportPlan.model_json_schema(), indent=2)


def _call_llm(client: OpenAI, messages: list[dict[str, Any]], model: str) -> str:
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=0.3,
    )
    return response.choices[0].message.content or ""


def build_report_plan(
    user_prompt: str,
    data_context: str,
    openai_api_key: str,
    model: str = "gpt-4o",
) -> ReportPlan:
    """
    Generate and validate a ReportPlan from the user prompt + data context.
    Raises RuntimeError if both attempts fail.
    """
    client = OpenAI(api_key=openai_api_key)

    messages: list[dict[str, Any]] = [
        {"role": "system", "content": _SYSTEM_PROMPT},
        {
            "role": "user",
            "content": _USER_TEMPLATE.format(
                user_prompt=user_prompt,
                data_context=data_context,
                schema_json=_get_schema_json(),
            ),
        },
    ]

    last_error: Exception | None = None

    for attempt in range(2):
        try:
            raw = _call_llm(client, messages, model)
            logger.debug("LLM raw output (attempt %d):\n%s", attempt + 1, raw)
            parsed = json.loads(raw)
            plan = ReportPlan.model_validate(parsed)
            return plan
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = exc
            logger.warning("Attempt %d failed validation: %s", attempt + 1, exc)
            if attempt == 0:
                # Feed the error back so the LLM can self-correct
                messages.append({"role": "assistant", "content": raw})
                messages.append(
                    {
                        "role": "user",
                        "content": (
                            f"Your output failed validation with this error:\n{exc}\n\n"
                            "Please fix the JSON and return a corrected ReportPlan only."
                        ),
                    }
                )

    raise RuntimeError(
        f"Failed to produce a valid ReportPlan after 2 attempts. Last error: {last_error}"
    )
