"""
SQLAlchemy models representing the existing database schema.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime, Date, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

from utils.logger import setup_logger


logger = setup_logger(__name__)

Base = declarative_base()


class Comment(Base):
    __tablename__ = 'tbl_comments'
    __table_args__ = (
        Index('idx_contact_created', 'contact_id', 'created'),
        Index('idx_status', 'status'),
        {'extend_existing': True}
    )

    id                 = Column(Integer, primary_key=True, autoincrement=True)
    comments_id        = Column(Integer, nullable=True)
    contact_id         = Column(String(255), nullable=False, index=True)
    comments           = Column(Text, nullable=False)
    added_by           = Column(String(100), nullable=True)
    status             = Column(String(50), nullable=True, default='customer_comment')
    deleted            = Column(Integer, nullable=True, default=0)
    created            = Column(DateTime, nullable=False, server_default=func.now())
    due_date           = Column(Date, nullable=True)
    estimated_duration = Column(String(100), nullable=True)

    def __repr__(self):
        return f"<Comment(id={self.id}, contact_id={self.contact_id}, status={self.status})>"

    def is_ai_generated_task(self):
        return self.status == 'ai_generated_task'

    def is_soft_deleted(self):
        return self.deleted == 1

    def to_dict(self):
        return {
            'id':                 self.id,
            'contact_id':         self.contact_id,
            'comments':           self.comments,
            'status':             self.status,
            'added_by':           self.added_by,
            'created':            self.created.isoformat() if self.created else None,
            'deleted':            self.deleted,
            'due_date':           self.due_date.isoformat() if self.due_date else None,
            'estimated_duration': self.estimated_duration,
        }


class Contact(Base):
    __tablename__ = 'contacts'
    __table_args__ = {'extend_existing': True}

    id             = Column(Integer, primary_key=True, autoincrement=True)
    contact_id     = Column(String(255), nullable=False, index=True)
    name           = Column(String(255), nullable=True)
    email          = Column(String(255), nullable=True)
    company_name   = Column(String(255), nullable=True)
    country        = Column(String(100), nullable=True)
    contact        = Column(String(100), nullable=True)
    message        = Column(Text, nullable=True)
    message_type   = Column(String(50), nullable=True)
    page_url       = Column(Text, nullable=True)
    status         = Column(String(50), nullable=True)
    tab_no         = Column(Integer, nullable=True)
    board_sequence = Column(Integer, nullable=True)
    is_deleted     = Column(Integer, nullable=True, default=0)
    created        = Column(DateTime, nullable=True)
    updated        = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<Contact(contact_id={self.contact_id}, company_name={self.company_name})>"


class CompanyTask(Base):
    __tablename__ = 'tbl_company_task'
    __table_args__ = {'extend_existing': True}

    id            = Column(Integer, primary_key=True, autoincrement=True)
    task_id       = Column(String(255), nullable=True, index=True)
    contact_id    = Column(String(255), nullable=False, index=True)
    task_message  = Column(Text, nullable=False)
    task_datetime = Column(DateTime, nullable=True)
    added_by      = Column(String(100), nullable=True)
    updated_by    = Column(String(100), nullable=True)
    status        = Column(String(50), nullable=True, default='active')
    task_status   = Column(String(50), nullable=True, default='Pending')
    deleted       = Column(Integer, nullable=True, default=0)
    created       = Column(DateTime, nullable=True, server_default=func.now())

    def __repr__(self):
        return f"<CompanyTask(task_id={self.task_id}, contact_id={self.contact_id}, task_status={self.task_status})>"

    def to_dict(self):
        return {
            'id':            self.id,
            'task_id':       self.task_id,
            'contact_id':    self.contact_id,
            'task_message':  self.task_message,
            'task_datetime': self.task_datetime.isoformat() if self.task_datetime else None,
            'added_by':      self.added_by,
            'updated_by':    self.updated_by,
            'status':        self.status,
            'task_status':   self.task_status,
            'deleted':       self.deleted,
            'created':       self.created.isoformat() if self.created else None,
        }