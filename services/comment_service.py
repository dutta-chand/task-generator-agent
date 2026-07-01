"""
Comment Service - Manages reading and writing comments from/to database.
"""

import uuid
from datetime import date, datetime
from sqlalchemy.exc import SQLAlchemyError
from database.connection import db_manager
from database.models import Comment, Contact, CompanyTask
from utils.logger import setup_logger


logger = setup_logger(__name__)

TASK_ADDED_BY  = 'AI_TaskGenerator'
TASK_STATUS_PENDING   = 'Pending'
TASK_STATUS_COMPLETED = 'Completed'
TASK_STATUS_CANCELLED = 'Cancelled'


class CommentService:
    """Service for managing comments and company tasks in the database."""

    # ------------------------------------------------------------------ #
    # Comments
    # ------------------------------------------------------------------ #

    @staticmethod
    def get_customer_comments(contact_id):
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
        session = None
        try:
            session = db_manager.get_session()
            contacts = session.query(Comment.contact_id).filter(
                Comment.deleted == 0
            ).distinct().all()
            return [c[0] for c in contacts]
        except SQLAlchemyError as e:
            logger.error(f"Database error fetching contact list: {e}")
            return []
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def get_ai_generated_tasks(contact_id):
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
                added_by=TASK_ADDED_BY,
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

    # ------------------------------------------------------------------ #
    # Company Tasks  (tbl_company_task)
    # ------------------------------------------------------------------ #

    @staticmethod
    def fetch_company_tasks(contact_id):
        """Return all non-deleted company tasks for a contact."""
        session = None
        try:
            session = db_manager.get_session()
            tasks = session.query(CompanyTask).filter(
                CompanyTask.contact_id == contact_id,
                (CompanyTask.deleted == 0) | (CompanyTask.deleted == None)
            ).order_by(CompanyTask.created.asc()).all()
            for t in tasks:
                session.expunge(t)
            return tasks
        except SQLAlchemyError as e:
            logger.error(f"Database error fetching company tasks for contact {contact_id}: {e}")
            return []
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def fetch_pending_tasks(contact_id):
        """Return Pending company tasks for a contact."""
        session = None
        try:
            session = db_manager.get_session()
            tasks = session.query(CompanyTask).filter(
                CompanyTask.contact_id == contact_id,
                CompanyTask.task_status == TASK_STATUS_PENDING,
                (CompanyTask.deleted == 0) | (CompanyTask.deleted == None)
            ).order_by(CompanyTask.created.asc()).all()
            for t in tasks:
                session.expunge(t)
            return tasks
        except SQLAlchemyError as e:
            logger.error(f"Database error fetching pending tasks for contact {contact_id}: {e}")
            return []
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def insert_company_task(contact_id, task_message, task_datetime=None,
                            task_status=None, added_by=None):
        """Insert a new task into tbl_company_task. Returns the created object or None."""
        session = None
        try:
            session = db_manager.get_session()
            new_task = CompanyTask(
                task_id      = str(uuid.uuid4()),
                contact_id   = contact_id,
                task_message = task_message,
                task_datetime= task_datetime,
                added_by     = added_by or TASK_ADDED_BY,
                updated_by   = added_by or TASK_ADDED_BY,
                status       = 'active',
                task_status  = task_status or TASK_STATUS_PENDING,
                deleted      = 0,
                created      = datetime.utcnow(),
            )
            session.add(new_task)
            session.commit()
            session.expunge(new_task)
            logger.info(f"Inserted company task for contact {contact_id}: {task_message[:60]}")
            return new_task
        except SQLAlchemyError as e:
            if session:
                session.rollback()
            logger.error(f"Database error inserting company task for contact {contact_id}: {e}")
            return None
        finally:
            if session:
                db_manager.close_session()

    @staticmethod
    def update_task_status(task_id, new_status, updated_by=None):
        """Update task_status for a given task_id. Returns True on success."""
        session = None
        try:
            session = db_manager.get_session()
            task = session.query(CompanyTask).filter(
                CompanyTask.task_id == task_id
            ).first()
            if not task:
                logger.warning(f"update_task_status: task_id {task_id} not found")
                return False
            task.task_status = new_status
            task.updated_by  = updated_by or TASK_ADDED_BY
            session.commit()
            logger.info(f"Updated task {task_id} status to {new_status}")
            return True
        except SQLAlchemyError as e:
            if session:
                session.rollback()
            logger.error(f"Database error updating task status for {task_id}: {e}")
            return False
        finally:
            if session:
                db_manager.close_session()