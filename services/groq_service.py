"""
Groq Service - Handles interaction with Groq API for task generation.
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
            raise ImportError("groq package is not installed.")

        self.client      = Groq(api_key=Config.GROQ_API_KEY)
        self.model       = Config.GROQ_MODEL
        self.timeout     = Config.GROQ_TIMEOUT
        self.max_retries = Config.GROQ_MAX_RETRIES
        self.retry_delay = Config.GROQ_RETRY_DELAY

        logger.info(f"Groq service initialized with model: {self.model}")

    def generate_tasks(self, conversation_context: str,
                       pending_tasks: list = None,
                       completed_tasks: list = None) -> Tuple[bool, List[Dict], str]:
        """
        Generate tasks from conversation context using Groq API.

        Args:
            conversation_context: customer conversation text
            pending_tasks:  list of task message strings still pending
            completed_tasks: list of task message strings already completed

        Returns:
            (success, tasks_list, error_message)
        """
        if not conversation_context or not conversation_context.strip():
            logger.warning("Conversation context is empty")
            return False, [], "Empty conversation context"

        today         = date.today().isoformat()
        system_prompt = self._build_system_prompt(today)
        user_message  = self._build_user_message(
            conversation_context, today,
            pending_tasks   or [],
            completed_tasks or []
        )

        for attempt in range(self.max_retries):
            try:
                logger.info(f"Generating tasks from Groq API (attempt {attempt + 1}/{self.max_retries})")

                response = self.client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user",   "content": user_message}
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
                    for i, t in enumerate(tasks):
                        logger.info(
                            f"Task[{i}] due_date={t.get('due_date')} "
                            f"title={t.get('title', '')[:50]}"
                        )
                    logger.info(f"Successfully generated {len(tasks)} tasks")
                    return True, tasks, ""
                else:
                    logger.warning(f"Failed to parse response: {error}")
                    if attempt < self.max_retries - 1:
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
1. Only generate tasks based on information explicitly present in the conversation or context.
2. Never invent information not present in the conversation.
3. Generate 15 to 20 concise, practical, non-generic, unique tasks.
4. No two tasks should be duplicates or near-duplicates.
5. NEVER regenerate a task that is already marked Completed.
6. NEVER regenerate a task that is already Pending — carry it forward instead.
7. Only generate genuinely NEW tasks that do not already exist.
8. Every task MUST include a due_date in YYYY-MM-DD format inferred from urgency.
   - "urgent", "asap", "production issue", "blocked", "today" → {today} or +1 day
   - "tomorrow", "before Friday" → +1 to +3 days
   - Normal follow-up → +3 to +7 days
   - Documentation, cleanup, improvements → +7 to +14 days
9. Distribute due_dates naturally across the next 14 days.
10. Each task MUST include estimated_duration e.g. "30 minutes", "1 hour", "2 hours".

You MUST respond ONLY with valid JSON, no markdown fences, no extra text.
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

IMPORTANT: due_date is MANDATORY on every task. Never omit it. Never set it to null.
If no new tasks remain, return: {{"tasks": []}}
"""

    def _build_user_message(self, conversation_context: str, today: str,
                            pending_tasks: list, completed_tasks: list) -> str:
        pending_block = ""
        if pending_tasks:
            pending_lines = "\n".join(f"  - {t}" for t in pending_tasks)
            pending_block = f"""
PENDING TASKS (still active — carry these forward, do NOT regenerate):
{pending_lines}
"""

        completed_block = ""
        if completed_tasks:
            completed_lines = "\n".join(f"  - {t}" for t in completed_tasks)
            completed_block = f"""
COMPLETED TASKS (already done — do NOT regenerate these):
{completed_lines}
"""

        return f"""Analyze the following customer conversation and generate 15 to 20 NEW follow-up tasks.
Today's date is {today}.
{pending_block}{completed_block}
Customer Conversation:
{conversation_context}

INSTRUCTIONS:
- Do NOT repeat any Pending task listed above.
- Do NOT repeat any Completed task listed above.
- Generate only tasks that are genuinely new and not already covered above.
- Every task MUST include a due_date in YYYY-MM-DD format.
- Every task MUST include estimated_duration.
- Respond with valid JSON only — no markdown, no code fences, no extra text."""

    def _parse_response(self, response_text: str) -> Tuple[bool, List[Dict], str]:
        if not response_text:
            return False, [], "Empty response from API"

        try:
            cleaned = response_text.strip()
            if cleaned.startswith("```"):
                lines   = cleaned.split("\n")
                cleaned = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])

            start_idx = cleaned.find('{')
            end_idx   = cleaned.rfind('}') + 1

            if start_idx == -1 or end_idx == 0:
                logger.error(f"No JSON found in response: {response_text[:200]}")
                return False, [], "No JSON object found in response"

            json_str      = cleaned[start_idx:end_idx]
            response_json = json.loads(json_str)

        except json.JSONDecodeError as e:
            logger.error(f"JSON parsing error: {e}")
            return False, [], f"Invalid JSON in response: {str(e)}"

        is_valid, error = JSONValidator.validate_tasks_response(response_json)
        if not is_valid:
            logger.error(f"Invalid response structure: {error}")
            return False, [], error

        tasks = response_json.get('tasks', [])

        today = date.today()
        for i, task in enumerate(tasks):
            raw_due = task.get('due_date')
            if not raw_due or str(raw_due).strip().lower() in ('null', 'none', ''):
                fallback        = (today + timedelta(days=3 + i)).isoformat()
                task['due_date'] = fallback
                logger.warning(
                    f"Task '{task.get('title', '')}' missing due_date — assigned fallback {fallback}"
                )
            else:
                task['due_date'] = str(raw_due).strip()[:10]

        return True, tasks, ""