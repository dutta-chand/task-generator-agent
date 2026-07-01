"""
SQLAlchemy models representing the existing database schema.
Maps to the tbl_comments table in the leads database.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Date, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

from utils.logger import setup_logger


logger = setup_logger(__name__)

Base = declarative_base()


class Comment(Base):
    """
    ORM model for tbl_comments table.
    Represents customer comments and AI-generated tasks.
    Maps to actual database schema with proper column names.
    """

    __tablename__ = 'tbl_comments'
    __table_args__ = (
        Index('idx_contact_created', 'contact_id', 'created'),
        Index('idx_status', 'status'),
        {'extend_existing': True}
    )

    id = Column(Integer, primary_key=True, autoincrement=True)
    comments_id = Column(Integer, nullable=True)
    contact_id = Column(String(255), nullable=False, index=True)
    comments = Column(Text, nullable=False)
    added_by = Column(String(100), nullable=True)
    status = Column(String(50), nullable=True, default='customer_comment')
    deleted = Column(Integer, nullable=True, default=0)
    created = Column(DateTime, nullable=False, server_default=func.now())
    due_date = Column(Date, nullable=True)
    estimated_duration = Column(String(100), nullable=True)

    def __repr__(self):
        return (f"<Comment(id={self.id}, contact_id={self.contact_id}, "
                f"status={self.status}, created={self.created})>")

    def is_ai_generated_task(self):
        """Check if this comment is an AI-generated task."""
        return self.status == 'ai_generated_task'

    def is_soft_deleted(self):
        """Check if this comment is soft deleted."""
        return self.deleted == 1

    def to_dict(self):
        """Convert model to dictionary."""
        return {
            'id': self.id,
            'contact_id': self.contact_id,
            'comments': self.comments,
            'status': self.status,
            'added_by': self.added_by,
            'created': self.created.isoformat() if self.created else None,
            'deleted': self.deleted,
            'due_date': self.due_date.isoformat() if self.due_date else None,
            'estimated_duration': self.estimated_duration,
        }


class Contact(Base):
    """
    ORM model for contacts table.
    Used to retrieve company_name associated with a contact_id.
    """

    __tablename__ = 'contacts'
    __table_args__ = {'extend_existing': True}

    id = Column(Integer, primary_key=True, autoincrement=True)
    contact_id = Column(String(255), nullable=False, index=True)
    name = Column(String(255), nullable=True)
    email = Column(String(255), nullable=True)
    company_name = Column(String(255), nullable=True)
    country = Column(String(100), nullable=True)
    contact = Column(String(100), nullable=True)
    message = Column(Text, nullable=True)
    message_type = Column(String(50), nullable=True)
    page_url = Column(Text, nullable=True)
    status = Column(String(50), nullable=True)
    tab_no = Column(Integer, nullable=True)
    board_sequence = Column(Integer, nullable=True)
    is_deleted = Column(Integer, nullable=True, default=0)
    created = Column(DateTime, nullable=True)
    updated = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<Contact(contact_id={self.contact_id}, company_name={self.company_name})>"