"""
Daily Task Scheduler - Orchestrates the task generation workflow.
Runs on-demand when triggered by user or API.
"""

from config.settings import Config
from database.connection import db_manager
from services.comment_service import CommentService
from services.conversation_service import ConversationService
from services.task_service import TaskService
from services.groq_service import GroqService
from utils.logger import setup_logger


logger = setup_logger(__name__)


class DailyTaskScheduler:
    """Orchestrates on-demand task generation for all customers."""

    def __init__(self):
        self.comment_service = CommentService()
        self.conversation_service = ConversationService()
        self.task_service = TaskService()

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
            logger.error("Groq service is not available. Skipping task generation.")
            return {'success': False, 'error': 'Groq service is not available'}

        customers = self.comment_service.get_all_customers()

        if not customers:
            logger.info("No customers found in database")
            return {'success': True, 'generated_tasks': [], 'message': 'No customers found in database'}

        logger.info(f"Processing {len(customers)} customers")

        stats = {
            'total_customers': len(customers),
            'processed': 0,
            'skipped': 0,
            'tasks_generated': 0,
            'errors': 0
        }

        all_generated_tasks = []

        for customer_id in customers:
            try:
                tasks = self._process_customer(customer_id, stats)
                all_generated_tasks.extend(tasks)
            except Exception as e:
                logger.error(f"Unexpected error processing customer {customer_id}: {e}")
                stats['errors'] += 1
                continue

        self._log_summary(stats)

        return {
            'success': True,
            'generated_tasks': all_generated_tasks,
            'stats': stats
        }

    def _process_customer(self, customer_id, stats):
        logger.info(f"\n--- Processing Contact {customer_id} ---")

        generated_tasks = []

        comments = self.comment_service.get_customer_comments(customer_id)
        comment_count = len(comments)
        logger.info(f"Found {comment_count} comments")

        if comment_count < Config.MIN_CONVERSATION_LENGTH:
            logger.info(f"Skipping: Insufficient conversation history (min: {Config.MIN_CONVERSATION_LENGTH})")
            stats['skipped'] += 1
            return generated_tasks

        context = self.conversation_service.build_conversation_context(comments)

        if not context['is_valid']:
            logger.info("Skipping: No valid contact comments found")
            stats['skipped'] += 1
            return generated_tasks

        logger.info(f"Conversation hash: {context['hash'][:16]}...")

        existing_tasks = self.comment_service.get_ai_generated_tasks(customer_id)

        if self.conversation_service.has_tasks_for_conversation(existing_tasks, context['hash']):
            logger.info("Skipping: Tasks already generated for this conversation")
            stats['skipped'] += 1
            return generated_tasks

        # Fetch company_name once per contact for the task result payload
        company_name = self.comment_service.get_company_name(customer_id)
        logger.info(f"Company name for {customer_id}: '{company_name}'")

        success, raw_tasks, error = self.groq_service.generate_tasks(context['conversation'])

        if not success:
            logger.error(f"Task generation failed: {error}")
            stats['errors'] += 1
            return generated_tasks

        if not raw_tasks:
            logger.info("No tasks generated for this conversation")
            stats['processed'] += 1
            return generated_tasks

        valid_tasks, invalid_count = self.task_service.validate_tasks(raw_tasks)

        if invalid_count > 0:
            logger.warning(f"Skipped {invalid_count} invalid tasks")

        if not valid_tasks:
            logger.warning("No valid tasks after validation")
            stats['processed'] += 1
            return generated_tasks

        valid_tasks = self.task_service.prioritize_tasks(valid_tasks)
        valid_tasks = self.task_service.filter_tasks_by_max(valid_tasks, Config.MAX_TASKS_PER_CUSTOMER)

        for task in valid_tasks:
            due_date           = task.get('due_date') or None
            estimated_duration = task.get('estimated_duration') or None

            result = self.comment_service.save_task(
                contact_id=customer_id,
                title=task.get('title', ''),
                description=task.get('description', ''),
                priority=task.get('priority', 'medium'),
                conversation_hash=context['hash'],
                due_date=due_date,
                estimated_duration=estimated_duration
            )

            if result:
                task_result = {
                    'customer':            f"Contact {customer_id}",
                    'company_name':        company_name or 'N/A',
                    'title':               task.get('title', ''),
                    'description':         task.get('description', ''),
                    'priority':            task.get('priority', 'medium'),
                    'due_date':            task.get('due_date') or '',
                    'estimated_duration':  estimated_duration or '',
                }
                generated_tasks.append(task_result)
                logger.info(f"✓ Saved task: {task.get('title')} | company: {company_name} | due: {due_date}")
            else:
                logger.error(f"✗ Failed to save task: {task.get('title')}")

        logger.info(f"Generated and saved {len(generated_tasks)} tasks")
        stats['processed'] += 1
        stats['tasks_generated'] += len(generated_tasks)

        return generated_tasks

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