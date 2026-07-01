"""
Validation utilities for task data and API responses.
"""

from utils.logger import setup_logger


logger = setup_logger(__name__)


class TaskValidator:
    """Validator for task data structures."""

    VALID_PRIORITIES = {'high', 'medium', 'low'}
    MIN_TITLE_LENGTH = 3
    MAX_TITLE_LENGTH = 255
    MIN_DESCRIPTION_LENGTH = 10
    MAX_DESCRIPTION_LENGTH = 2000

    @staticmethod
    def validate_task_structure(task):
        """
        Validate task dictionary structure.

        Args:
            task (dict): Task dictionary

        Returns:
            tuple: (is_valid, error_message)
        """
        if not isinstance(task, dict):
            return False, f"Task must be a dictionary, got {type(task)}"

        required_fields = {'title', 'description', 'priority'}
        missing_fields = required_fields - set(task.keys())

        if missing_fields:
            return False, f"Missing required fields: {missing_fields}"

        return True, ""

    @staticmethod
    def validate_task_fields(task):
        """
        Validate individual task field values.

        Args:
            task (dict): Task dictionary

        Returns:
            tuple: (is_valid, error_message)
        """
        title = task.get('title', '')

        if not isinstance(title, str):
            return False, f"Title must be string, got {type(title)}"

        title = title.strip()
        if not title:
            return False, "Title cannot be empty"

        if len(title) < TaskValidator.MIN_TITLE_LENGTH:
            return False, f"Title too short (min: {TaskValidator.MIN_TITLE_LENGTH} chars)"

        if len(title) > TaskValidator.MAX_TITLE_LENGTH:
            return False, f"Title too long (max: {TaskValidator.MAX_TITLE_LENGTH} chars)"

        description = task.get('description', '')

        if not isinstance(description, str):
            return False, f"Description must be string, got {type(description)}"

        description = description.strip()
        if not description:
            return False, "Description cannot be empty"

        if len(description) < TaskValidator.MIN_DESCRIPTION_LENGTH:
            return False, f"Description too short (min: {TaskValidator.MIN_DESCRIPTION_LENGTH} chars)"

        if len(description) > TaskValidator.MAX_DESCRIPTION_LENGTH:
            return False, f"Description too long (max: {TaskValidator.MAX_DESCRIPTION_LENGTH} chars)"

        priority = task.get('priority', '').lower()

        if priority not in TaskValidator.VALID_PRIORITIES:
            return False, f"Priority must be one of {TaskValidator.VALID_PRIORITIES}, got {priority}"

        return True, ""


class JSONValidator:
    """Validator for API response JSON structures."""

    @staticmethod
    def validate_tasks_response(response_json):
        """
        Validate Groq API tasks response structure.

        Args:
            response_json (dict): Parsed JSON response

        Returns:
            tuple: (is_valid, error_message)
        """
        if not isinstance(response_json, dict):
            return False, f"Response must be a dictionary, got {type(response_json)}"

        if 'tasks' not in response_json:
            return False, "Response missing 'tasks' field"

        tasks = response_json['tasks']
        if not isinstance(tasks, list):
            return False, f"'tasks' must be a list, got {type(tasks)}"

        return True, ""