"""
Daily Task Scheduler - Orchestrates the task generation workflow.
"""

from datetime import datetime
from config.settings import Config
from services.comment_service import CommentService
from services.conversation_service import ConversationService
from services.task_service import TaskService
from services.groq_service import GroqService
from utils.logger import setup_logger


logger = setup_logger(__name__)

TASK_STATUS_PENDING   = 'Pending'
TASK_STATUS_COMPLETED = 'Completed'
TASK_STATUS_CANCELLED = 'Cancelled'


class DailyTaskScheduler:
    """Orchestrates on-demand task generation for all customers."""

    def __init__(self):
        self.comment_service      = CommentService()
        self.conversation_service = ConversationService()
        self.task_service         = TaskService()

        try:
            self.groq_service = GroqService()
        except Exception as e:
            logger.error(f"Failed to initialize Groq service: {e}")
            self.groq_service = None

    def run(self):
        logger.info("=" * 80)
        logger.info("STARTING TASK GENERATION RUN")
        logger.info("=" * 80)

        if not self.groq_service:
            logger.error("Groq service is not available.")
            return {'success': False, 'error': 'Groq service is not available'}

        customers = self.comment_service.get_all_customers()
        if not customers:
            logger.info("No customers found in database")
            return {'success': True, 'generated_tasks': [], 'message': 'No customers found'}

        logger.info(f"Processing {len(customers)} customers")

        stats = {
            'total_customers': len(customers),
            'processed':       0,
            'skipped':         0,
            'tasks_generated': 0,
            'errors':          0
        }

        all_generated_tasks = []

        for customer_id in customers:
            try:
                tasks = self._process_customer(customer_id, stats)
                all_generated_tasks.extend(tasks)
            except Exception as e:
                logger.error(f"Unexpected error processing customer {customer_id}: {e}")
                stats['errors'] += 1

        self._log_summary(stats)

        return {
            'success':         True,
            'generated_tasks': all_generated_tasks,
            'stats':           stats
        }

    def _process_customer(self, customer_id, stats):
        logger.info(f"\n--- Processing Contact {customer_id} ---")

        generated_tasks = []

        # Load conversation comments
        comments      = self.comment_service.get_customer_comments(customer_id)
        comment_count = len(comments)
        logger.info(f"Found {comment_count} comments")

        if comment_count < Config.MIN_CONVERSATION_LENGTH:
            logger.info(f"Skipping: Insufficient conversation history")
            stats['skipped'] += 1
            return generated_tasks

        context = self.conversation_service.build_conversation_context(comments)
        if not context['is_valid']:
            logger.info("Skipping: No valid contact comments found")
            stats['skipped'] += 1
            return generated_tasks

        logger.info(f"Conversation hash: {context['hash'][:16]}...")

        # Load existing company tasks
        all_company_tasks = self.comment_service.fetch_company_tasks(customer_id)
        pending_tasks     = [
            t.task_message for t in all_company_tasks
            if t.task_status == TASK_STATUS_PENDING
        ]
        completed_tasks   = [
            t.task_message for t in all_company_tasks
            if t.task_status == TASK_STATUS_COMPLETED
        ]

        logger.info(
            f"Existing company tasks — pending: {len(pending_tasks)}, "
            f"completed: {len(completed_tasks)}"
        )

        # Fetch company name for display
        company_name = self.comment_service.get_company_name(customer_id)

        # Generate new tasks via LLM
        success, raw_tasks, error = self.groq_service.generate_tasks(
            conversation_context=context['conversation'],
            pending_tasks=pending_tasks,
            completed_tasks=completed_tasks
        )

        if not success:
            logger.error(f"Task generation failed: {error}")
            stats['errors'] += 1
            # Still surface pending tasks to frontend even if LLM fails
            for pt in all_company_tasks:
                if pt.task_status == TASK_STATUS_PENDING:
                    generated_tasks.append(self._company_task_to_result(pt, company_name))
            return generated_tasks

        # Validate and prioritise new tasks
        valid_tasks, invalid_count = self.task_service.validate_tasks(raw_tasks or [])
        if invalid_count:
            logger.warning(f"Skipped {invalid_count} invalid tasks")

        valid_tasks = self.task_service.prioritize_tasks(valid_tasks)
        valid_tasks = self.task_service.filter_tasks_by_max(
            valid_tasks, Config.MAX_TASKS_PER_CUSTOMER
        )

        # Save new tasks to tbl_company_task and tbl_comments
        for task in valid_tasks:
            due_date_str       = task.get('due_date') or None
            estimated_duration = task.get('estimated_duration') or None
            task_datetime      = None

            if due_date_str:
                try:
                    task_datetime = datetime.strptime(due_date_str, '%Y-%m-%d')
                except ValueError:
                    pass

            # Save to tbl_company_task
            saved_ct = self.comment_service.insert_company_task(
                contact_id   = customer_id,
                task_message = (
                    f"[{task.get('priority', 'medium').upper()}] "
                    f"{task.get('title', '')}: {task.get('description', '')}"
                ),
                task_datetime = task_datetime,
                task_status   = TASK_STATUS_PENDING,
            )

            # Also save to tbl_comments for backward compatibility
            self.comment_service.save_task(
                contact_id         = customer_id,
                title              = task.get('title', ''),
                description        = task.get('description', ''),
                priority           = task.get('priority', 'medium'),
                conversation_hash  = context['hash'],
                due_date           = due_date_str,
                estimated_duration = estimated_duration,
            )

            task_id = saved_ct.task_id if saved_ct else None

            task_result = {
                'task_id':             task_id,
                'customer':            f"Contact {customer_id}",
                'company_name':        company_name or 'N/A',
                'title':               task.get('title', ''),
                'description':         task.get('description', ''),
                'priority':            task.get('priority', 'medium'),
                'due_date':            due_date_str or '',
                'estimated_duration':  estimated_duration or '',
                'task_status':         TASK_STATUS_PENDING,
                'is_new':              True,
            }
            generated_tasks.append(task_result)
            logger.info(
                f"[ok] New task saved: {task.get('title')} | "
                f"due: {due_date_str} | company: {company_name}"
            )

        # Append pending tasks from previous runs so frontend shows them too
        for pt in all_company_tasks:
            if pt.task_status == TASK_STATUS_PENDING:
                generated_tasks.append(self._company_task_to_result(pt, company_name))
                logger.info(f"  Carrying forward pending: {pt.task_message[:60]}")

        logger.info(f"Total tasks for contact: {len(generated_tasks)}")
        stats['processed']       += 1
        stats['tasks_generated'] += len(valid_tasks)

        return generated_tasks

    @staticmethod
    def _company_task_to_result(company_task, company_name):
        """Convert a CompanyTask ORM object to the standard result dict."""
        return {
            'task_id':            company_task.task_id,
            'customer':           f"Contact {company_task.contact_id}",
            'company_name':       company_name or 'N/A',
            'title':              company_task.task_message,
            'description':        '',
            'priority':           'medium',
            'due_date':           (
                company_task.task_datetime.strftime('%Y-%m-%d')
                if company_task.task_datetime else ''
            ),
            'estimated_duration': '',
            'task_status':        company_task.task_status or 'Pending',
            'is_new':             False,
        }

    def _log_summary(self, stats):
        logger.info("\n" + "=" * 80)
        logger.info("TASK GENERATION SUMMARY")
        logger.info("=" * 80)
        logger.info(f"Total Customers:      {stats['total_customers']}")
        logger.info(f"Processed:            {stats['processed']}")
        logger.info(f"Skipped:              {stats['skipped']}")
        logger.info(f"Tasks Generated:      {stats['tasks_generated']}")
        logger.info(f"Errors:               {stats['errors']}")
        logger.info("=" * 80)