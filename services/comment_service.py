"""
Comment Service - Manages reading and writing comments from/to database.
Uses actual database column names: contact_id, comments, status, added_by, created, deleted
"""

from datetime import date
from sqlalchemy.exc import SQLAlchemyError
from database.connection import db_manager
from database.models import Comment, Contact
from utils.logger import setup_logger


logger = setup_logger(__name__)


class CommentService:
    """Service for managing comments in the database."""

    @staticmethod
    def get_customer_comments(contact_id):
        """
        Retrieve all non-deleted comments for a specific contact,
        including company_name via LEFT JOIN on contacts table.

        Args:
            contact_id (str): The contact ID

        Returns:
            list: List of dicts with comment fields + company_name
        """
        session = None
        try:
            session = db_manager.get_session()

            rows = (
                session.query(Comment, Contact.company_name)
                .outerjoin(Contact, Comment.contact_id == Contact.contact_id)
                .filter(
                    Comment.contact_id == contact_id,
                    Comment.deleted == 0
                )
                .order_by(Comment.created.asc())
                .all()
            )

            results = []
            for comment, company_name in rows:
                session.expunge(comment)
                # Attach company_name as a plain attribute so downstream code
                # can access it via comment.company_name without touching the ORM
                comment.company_name = company_name or ''
                results.append(comment)

            return results

        except SQLAlchemyError as e:
            logger.error(f"Database error fetching comments for contact {contact_id}: {e}")
            return []
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def get_all_customers():
        """
        Get list of all unique contact IDs (customers) with non-deleted comments.

        Returns:
            list: List of unique contact IDs
        """
        session = None
        try:
            session = db_manager.get_session()
            contacts = session.query(Comment.contact_id).filter(
                Comment.deleted == 0
            ).distinct().all()
            contact_ids = [c[0] for c in contacts]
            return contact_ids
        except SQLAlchemyError as e:
            logger.error(f"Database error fetching contact list: {e}")
            return []
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def get_ai_generated_tasks(contact_id):
        """
        Retrieve AI-generated tasks for a specific contact.
        Excludes soft-deleted tasks.

        Args:
            contact_id (str): The contact ID

        Returns:
            list: List of Comment objects with company_name attached
        """
        session = None
        try:
            session = db_manager.get_session()

            rows = (
                session.query(Comment, Contact.company_name)
                .outerjoin(Contact, Comment.contact_id == Contact.contact_id)
                .filter(
                    Comment.contact_id == contact_id,
                    Comment.status == 'ai_generated_task',
                    Comment.deleted == 0
                )
                .order_by(Comment.created.desc())
                .all()
            )

            results = []
            for comment, company_name in rows:
                session.expunge(comment)
                comment.company_name = company_name or ''
                results.append(comment)

            return results

        except SQLAlchemyError as e:
            logger.error(f"Database error fetching AI tasks for contact {contact_id}: {e}")
            return []
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def get_company_name(contact_id):
        """
        Fetch company_name for a given contact_id from the contacts table.

        Args:
            contact_id (str): The contact ID

        Returns:
            str: company_name or empty string
        """
        session = None
        try:
            session = db_manager.get_session()
            row = session.query(Contact.company_name).filter(
                Contact.contact_id == contact_id
            ).first()
            return (row[0] or '') if row else ''
        except SQLAlchemyError as e:
            logger.error(f"Database error fetching company_name for contact {contact_id}: {e}")
            return ''
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def save_task(contact_id, title, description, priority, conversation_hash,
                  due_date=None, estimated_duration=None):
        """
        Save an AI-generated task to the database.

        Args:
            contact_id (str): The contact ID
            title (str): Task title
            description (str): Task description
            priority (str): Task priority (high/medium/low)
            conversation_hash (str): Hash of conversation for duplicate detection
            due_date (str|date|None): Optional due date in YYYY-MM-DD format or date object
            estimated_duration (str|None): Optional estimated duration string

        Returns:
            Comment: The created Comment object, or None on failure
        """
        session = None
        try:
            session = db_manager.get_session()

            task_comment = (
                f"[PRIORITY: {priority.upper()}]\n"
                f"Title: {title}\n"
                f"Description: {description}\n"
                f"[CONVERSATION_HASH: {conversation_hash}]"
            )

            parsed_due_date = None
            if due_date:
                if isinstance(due_date, date):
                    parsed_due_date = due_date
                else:
                    try:
                        from datetime import datetime as dt
                        parsed_due_date = dt.strptime(str(due_date), '%Y-%m-%d').date()
                    except (ValueError, TypeError):
                        logger.warning(f"Invalid due_date format: {due_date}, storing as None")

            comment = Comment(
                contact_id=contact_id,
                comments=task_comment,
                status='ai_generated_task',
                added_by='AI_TaskGenerator',
                deleted=0,
                due_date=parsed_due_date,
                estimated_duration=estimated_duration
            )

            session.add(comment)
            session.commit()

            logger.info(f"Task saved for contact {contact_id}: {title} (due: {parsed_due_date})")
            session.expunge(comment)
            return comment

        except SQLAlchemyError as e:
            if session:
                session.rollback()
            logger.error(f"Database error saving task for contact {contact_id}: {e}")
            return None
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def get_customer_comment_count(contact_id):
        """
        Get total non-deleted comment count for a contact.

        Args:
            contact_id (str): The contact ID

        Returns:
            int: Count of non-deleted comments
        """
        session = None
        try:
            session = db_manager.get_session()
            count = session.query(Comment).filter(
                Comment.contact_id == contact_id,
                Comment.deleted == 0
            ).count()
            return count
        except SQLAlchemyError as e:
            logger.error(f"Database error counting comments for contact {contact_id}: {e}")
            return 0
        finally:
            if session:
                db_manager.close_session()