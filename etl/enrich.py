"""
enrich.py — use Groq LLM to normalize / tag rows that need semantic processing.

Strategy: batch rows → single prompt per batch → parse structured JSON response
          → merge enriched fields back onto the DataFrame.
"""

import json
import logging
import math
from typing import Any

import pandas as pd
from groq import Groq

from .config import GroqConfig

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Prompt template — edit this to match YOUR data's normalization needs.
# ---------------------------------------------------------------------------
SYSTEM_PROMPT = """
You are a data normalization assistant.
Given a JSON array of records, return a JSON array of the same length where
each element contains ONLY the following enriched fields:

  - "category"   : string — inferred category / topic of the record
  - "sentiment"  : string — one of: "positive", "neutral", "negative"
  - "tags"       : list[str] — up to 5 relevant tags
  - "summary"    : string — one sentence summary (max 20 words)

Return ONLY valid JSON. No markdown, no explanation.
""".strip()


def _build_user_prompt(rows: list[dict[str, Any]]) -> str:
    return json.dumps(rows, ensure_ascii=False, default=str)


def _parse_response(content: str, expected_len: int) -> list[dict[str, Any]]:
    """Parse LLM JSON response; return empty dicts on failure."""
    try:
        parsed = json.loads(content)
        if isinstance(parsed, list) and len(parsed) == expected_len:
            return parsed
        logger.warning("Unexpected response length: got %d, expected %d", len(parsed), expected_len)
        return parsed[:expected_len] + [{}] * max(0, expected_len - len(parsed))
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse Groq response as JSON: %s", exc)
        return [{}] * expected_len


def enrich(
    df: pd.DataFrame,
    cfg: GroqConfig,
    text_columns: list[str],
    batch_size: int = 20,
) -> pd.DataFrame:
    """
    Send rows to Groq in batches and merge enriched fields back onto df.

    Args:
        df:           Cleaned DataFrame from transform().
        cfg:          GroqConfig with API key and model settings.
        text_columns: Column names whose values are sent to the LLM.
        batch_size:   Number of rows per API call (keep low to stay within token limits).

    Returns:
        DataFrame with additional columns: category, sentiment, tags, summary.
    """
    if df.empty:
        return df

    client = Groq(api_key=cfg.api_key)

    # Only send the columns the LLM needs — keeps prompts small
    available_cols = [c for c in text_columns if c in df.columns]
    if not available_cols:
        logger.warning("None of text_columns %s found in DataFrame — skipping enrichment.", text_columns)
        return df

    enriched_rows: list[dict[str, Any]] = []
    num_batches = math.ceil(len(df) / batch_size)

    for i in range(num_batches):
        batch_df = df.iloc[i * batch_size : (i + 1) * batch_size]
        payload = batch_df[available_cols].to_dict(orient="records")

        logger.info("Enriching batch %d/%d (%d rows)…", i + 1, num_batches, len(payload))
        try:
            response = client.chat.completions.create(
                model=cfg.model,
                max_tokens=cfg.max_tokens,
                temperature=cfg.temperature,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": _build_user_prompt(payload)},
                ],
            )
            content = response.choices[0].message.content or ""
            enriched_rows.extend(_parse_response(content, len(payload)))
        except Exception as exc:
            logger.error("Groq API error on batch %d: %s", i + 1, exc)
            enriched_rows.extend([{}] * len(payload))

    enriched_df = pd.DataFrame(enriched_rows, index=df.index)
    result = pd.concat([df, enriched_df], axis=1)
    logger.info("Enrichment complete — added columns: %s", list(enriched_df.columns))
    return result
