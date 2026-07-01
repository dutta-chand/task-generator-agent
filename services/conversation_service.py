"""
Conversation Service - Builds conversation context from comment history.
"""

import hashlib
from datetime import datetime
from utils.logger import setup_logger


logger = setup_logger(__name__)


class ConversationService:
    """Service for building conversation context."""
    
    @staticmethod
    def build_conversation_context(comments):
        """
        Build a clean conversation context from comment list.
        Filters out AI-generated tasks and formats customer conversation.
        Uses actual database column names: status, added_by, comments, created
        """
        if not comments:
            return {
                'conversation': '',
                'comment_count': 0,
                'hash': '',
                'is_valid': False
            }
        
        # Filter out AI-generated tasks to get only customer comments
        customer_comments = [
            c for c in comments 
            if c.status != 'ai_generated_task'
        ]
        
        if not customer_comments:
            return {
                'conversation': '',
                'comment_count': 0,
                'hash': '',
                'is_valid': False
            }
        
        # Build conversation string with timestamps
        conversation_lines = []
        for comment in customer_comments:
            timestamp = comment.created.strftime('%Y-%m-%d %H:%M:%S') if comment.created else 'Unknown'
            author = comment.added_by or 'Customer'
            conversation_lines.append(f"[{timestamp}] {author}: {comment.comments}")
        
        conversation_text = "\n\n".join(conversation_lines)
        
        # Generate deterministic hash of conversation for duplicate detection
        conversation_hash = ConversationService.hash_conversation(conversation_text)
        
        return {
            'conversation': conversation_text,
            'comment_count': len(customer_comments),
            'hash': conversation_hash,
            'is_valid': len(customer_comments) > 0
        }
    @staticmethod
    def hash_conversation(conversation_text):
        """
        Generate a deterministic hash of conversation for duplicate detection.
        
        Args:
            conversation_text (str): The conversation text
            
        Returns:
            str: SHA256 hash of conversation
        """
        return hashlib.sha256(conversation_text.encode()).hexdigest()
    
    @staticmethod
    def has_tasks_for_conversation(existing_tasks, conversation_hash):
        """
        Check if tasks already exist for this conversation hash.
        
        Args:
            existing_tasks (list): List of existing AI task Comment objects
            conversation_hash (str): The conversation hash
            
        Returns:
            bool: True if tasks already exist for this conversation
        """
        for task in existing_tasks:
            # Extract conversation hash from task comment
            if f"[CONVERSATION_HASH: {conversation_hash}]" in task.comments:
                logger.info(f"Duplicate task detected for conversation hash: {conversation_hash}")
                return True
        
        return False
    
    @staticmethod
    def extract_conversation_hash(task_comment_comments):
        """
        Extract conversation hash from a task comment.
        
        Args:
            task_comment_comments (str): The task comment text
            
        Returns:
            str: The conversation hash, or empty string if not found
        """
        try:
            start = task_comment_comments.find("[CONVERSATION_HASH: ")
            if start == -1:
                return ""
            start += len("[CONVERSATION_HASH: ")
            end = task_comment_comments.find("]", start)
            if end == -1:
                return ""
            return task_comment_comments[start:end]
        except Exception as e:
            logger.error(f"Error extracting conversation hash: {e}")
            return ""