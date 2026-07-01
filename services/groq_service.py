"""
Groq Service - Handles interaction with Groq API for task generation.
Implements retry logic, error handling, and JSON validation.
"""

import json
import time
from datetime import date, timedelta
from typing import Dict, List, Tuple

try:
    from groq import Groq
except ImportError:
    Groq = None

from config.settings import Config
from utils.logger import setup_logger
from utils.validators import JSONValidator


logger = setup_logger(__name__)


class GroqService:
    """Service for interacting with Groq API."""

    def __init__(self):
        if not Config.GROQ_API_KEY:
            raise ValueError("GROQ_API_KEY is not configured")
        if Groq is None:
            raise ImportError("groq package is not installed. Install with: pip install groq")

        self.client = Groq(api_key=Config.GROQ_API_KEY)
        self.model = Config.GROQ_MODEL
        self.timeout = Config.GROQ_TIMEOUT
        self.max_retries = Config.GROQ_MAX_RETRIES
        self.retry_delay = Config.GROQ_RETRY_DELAY

        logger.info(f"Groq service initialized with model: {self.model}")

    def generate_tasks(self, conversation_context: str) -> Tuple[bool, List[Dict], str]:
        if not conversation_context or not conversation_context.strip():
            logger.warning("Conversation context is empty")
            return False, [], "Empty conversation context"

        today = date.today().isoformat()
        system_prompt = self._build_system_prompt(today)
        user_message = self._build_user_message(conversation_context, today)

        for attempt in range(self.max_retries):
            try:
                logger.info(f"Generating tasks from Groq API (attempt {attempt + 1}/{self.max_retries})")

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_message}
                    ],
                    temperature=0.7,
                    top_p=0.9,
                    max_tokens=4096,
                    timeout=self.timeout
                )

                response_text = response.choices[0].message.content.strip()
                logger.info(f"Raw Groq response (first 500 chars): {response_text[:500]}")

                success, tasks, error = self._parse_response(response_text)
                if success:
                    # Debug: log due_date presence in each task
                    for i, t in enumerate(tasks):
                        logger.info(f"Task[{i}] due_date from Groq: {t.get('due_date')} | title: {t.get('title', '')[:40]}")
                    logger.info(f"Successfully generated {len(tasks)} tasks")
                    return True, tasks, ""
                else:
                    logger.warning(f"Failed to parse response: {error}")
                    if attempt < self.max_retries - 1:
                        logger.info(f"Retrying in {self.retry_delay} seconds...")
                        time.sleep(self.retry_delay)
                    continue

            except Exception as e:
                logger.error(f"Groq API error on attempt {attempt + 1}: {str(e)}")
                if "rate_limit" in str(e).lower():
                    wait_time = self.retry_delay * (2 ** attempt)
                    logger.warning(f"Rate limited. Waiting {wait_time} seconds...")
                    time.sleep(wait_time)
                elif attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
                else:
                    return False, [], f"API error after {self.max_retries} attempts: {str(e)}"

        return False, [], f"Failed to generate tasks after {self.max_retries} attempts"

    def _build_system_prompt(self, today: str) -> str:
        return f"""You are an expert business analyst and task management specialist.
Your role is to analyze customer conversations and generate actionable follow-up tasks.
Today's date is {today}.

CRITICAL RULES:
1. Only generate tasks based on information explicitly mentioned in the conversation
2. Never invent information not present in the conversation
3. Generate 15 to 20 concise, practical, non-generic, unique tasks
4. No two tasks should be duplicates or near-duplicates
5. Every single task MUST include a due_date field in YYYY-MM-DD format — this field is MANDATORY and must never be null or missing
6. Infer due_date from urgency signals in the conversation:
   - "urgent", "asap", "production issue", "customer blocked", "today" → {today} or +1 day
   - "tomorrow", "before Friday" → +1 to +3 days
   - Normal follow-up tasks → +3 to +7 days
   - Documentation, cleanup, refactoring, improvements → +7 to +14 days
7. Distribute due_dates naturally across the next 14 days — do NOT assign the same date to every task
8. Each task MUST include estimated_duration as a short string e.g. "30 minutes", "1 hour", "2 hours"

You MUST respond ONLY with valid JSON, no other text, no markdown fences.
Use this EXACT structure:
{{
    "tasks": [
        {{
            "title": "Concise task title",
            "description": "Detailed description of what needs to be done",
            "priority": "high|medium|low",
            "due_date": "YYYY-MM-DD",
            "estimated_duration": "1 hour"
        }}
    ]
}}

IMPORTANT: due_date is required on EVERY task. Never omit it. Never set it to null.
If no valid tasks can be generated, return: {{"tasks": []}}
"""

    def _build_user_message(self, conversation_context: str, today: str) -> str:
        return f"""Analyze the following customer conversation and generate 15 to 20 follow-up tasks.
Today's date is {today}.

Customer Conversation:
{conversation_context}

IMPORTANT: Every task MUST include a due_date in YYYY-MM-DD format based on urgency signals.
Every task MUST include estimated_duration.
Respond with valid JSON only — no markdown, no code fences, no extra text."""

    def _parse_response(self, response_text: str) -> Tuple[bool, List[Dict], str]:
        if not response_text:
            return False, [], "Empty response from API"

        try:
            # Strip markdown code fences if present
            cleaned = response_text.strip()
            if cleaned.startswith("```"):
                lines = cleaned.split("\n")
                # Remove first and last fence lines
                cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

            start_idx = cleaned.find('{')
            end_idx = cleaned.rfind('}') + 1

            if start_idx == -1 or end_idx == 0:
                logger.error(f"No JSON found in response: {response_text[:200]}")
                return False, [], "No JSON object found in response"

            json_str = cleaned[start_idx:end_idx]
            response_json = json.loads(json_str)

        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing error: {e}")
            return False, [], f"Invalid JSON in response: {str(e)}"

        is_valid, error = JSONValidator.validate_tasks_response(response_json)
        if not is_valid:
            logger.error(f"Invalid response structure: {error}")
            return False, [], error

        tasks = response_json.get('tasks', [])

        # Backfill missing due_dates so they never arrive as None
        today = date.today()
        for i, task in enumerate(tasks):
            raw_due = task.get('due_date')
            if not raw_due or str(raw_due).strip().lower() in ('null', 'none', ''):
                fallback = (today + timedelta(days=3 + i)).isoformat()
                logger.warning(f"Task '{task.get('title', '')}' missing due_date — assigning fallback {fallback}")
                task['due_date'] = fallback
            else:
                # Normalise: keep only YYYY-MM-DD
                task['due_date'] = str(raw_due).strip()[:10]

        if not tasks:
            logger.info("API returned empty tasks list")
            return True, [], ""

        return True, tasks, ""