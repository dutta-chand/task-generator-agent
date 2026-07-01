"""
Task Service - Manages task generation and validation.
"""

from utils.logger import setup_logger
from utils.validators import TaskValidator


logger = setup_logger(__name__)


class TaskService:
    """Service for managing task generation and validation."""
    
    @staticmethod
    def validate_task(task_dict):
        """
        Validate a single task dictionary.
        
        Args:
            task_dict (dict): Task with 'title', 'description', 'priority'
            
        Returns:
            tuple: (is_valid, error_message)
        """
        is_valid, message = TaskValidator.validate_task_structure(task_dict)
        if not is_valid:
            logger.warning(f"Invalid task structure: {message}")
            return False, message
        
        is_valid, message = TaskValidator.validate_task_fields(task_dict)
        if not is_valid:
            logger.warning(f"Invalid task fields: {message}")
            return False, message
        
        return True, ""
    
    @staticmethod
    def validate_tasks(tasks_list):
        """
        Validate a list of tasks.
        
        Args:
            tasks_list (list): List of task dictionaries
            
        Returns:
            tuple: (valid_tasks, invalid_count)
        """
        if not isinstance(tasks_list, list):
            logger.error(f"Tasks must be a list, got {type(tasks_list)}")
            return [], 0
        
        valid_tasks = []
        invalid_count = 0
        
        for task in tasks_list:
            is_valid, error = TaskService.validate_task(task)
            if is_valid:
                valid_tasks.append(task)
            else:
                invalid_count += 1
                logger.debug(f"Skipping invalid task: {error}")
        
        return valid_tasks, invalid_count
    
    @staticmethod
    def filter_tasks_by_max(tasks, max_tasks):
        """
        Filter tasks to maximum allowed per customer.
        
        Args:
            tasks (list): List of tasks
            max_tasks (int): Maximum tasks allowed
            
        Returns:
            list: Filtered list of tasks
        """
        if len(tasks) > max_tasks:
            logger.info(f"Limiting tasks from {len(tasks)} to {max_tasks}")
            return tasks[:max_tasks]
        return tasks
    
    @staticmethod
    def prioritize_tasks(tasks):
        """
        Sort tasks by priority (high > medium > low).
        
        Args:
            tasks (list): List of tasks
            
        Returns:
            list: Sorted list of tasks
        """
        priority_order = {'high': 0, 'medium': 1, 'low': 2}
        
        try:
            return sorted(
                tasks,
                key=lambda x: priority_order.get(x.get('priority', 'low'), 3)
            )
        except Exception as e:
            logger.error(f"Error prioritizing tasks: {e}")
            return tasks