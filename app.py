"""
Autonomous Task Generation Agent - Main Application
"""

import sys
from flask import Flask, render_template, jsonify, request

from config.settings import Config
from database.connection import DatabaseManager
from scheduler.daily_scheduler import DailyTaskScheduler
from services.comment_service import CommentService
from utils.logger import setup_logger


def create_app():
    app = Flask(__name__, template_folder='templates')
    app.config.from_object(Config)
    return app


def main():
    global logger
    logger = setup_logger("TaskGenerationAgent")

    logger.info("Starting Autonomous Task Generation Agent...")

    try:
        db_manager = DatabaseManager()
        db_manager.test_connection()
        logger.info("[ok] Database connection successful")
    except Exception as e:
        logger.error(f"✗ Database connection failed: {e}")
        sys.exit(1)

    app            = create_app()
    task_scheduler = DailyTaskScheduler()
    comment_svc    = CommentService()

    logger.info("[ok] Task scheduler service initialized")
    logger.info("[ok] Agent is running on http://127.0.0.1:5000")

    @app.route('/', methods=['GET'])
    def index():
        return render_template('index.html')

    @app.route('/health', methods=['GET'])
    def health():
        return jsonify({'status': 'ok', 'service': 'task_generation_agent'}), 200

    @app.route('/api/generate-tasks', methods=['POST'])
    def api_generate_tasks():
        try:
            logger.info("Manual task generation requested via API")
            result = task_scheduler.run()
            return jsonify(result), 200
        except Exception as e:
            logger.error(f"Error during manual task generation: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    @app.route('/api/update-task-status', methods=['POST'])
    def api_update_task_status():
        """Mark a company task as Completed / Pending / Cancelled."""
        try:
            data       = request.get_json(force=True) or {}
            task_id    = data.get('task_id')
            new_status = data.get('status')

            if not task_id or not new_status:
                return jsonify({'success': False, 'error': 'task_id and status are required'}), 400

            allowed = {'Pending', 'Completed', 'Cancelled'}
            if new_status not in allowed:
                return jsonify({'success': False, 'error': f'status must be one of {allowed}'}), 400

            ok = comment_svc.update_task_status(task_id, new_status)
            if ok:
                return jsonify({'success': True, 'task_id': task_id, 'status': new_status}), 200
            else:
                return jsonify({'success': False, 'error': 'Task not found or update failed'}), 404

        except Exception as e:
            logger.error(f"Error updating task status: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500

    try:
        app.run(host='127.0.0.1', port=5000, debug=False, use_reloader=False)
    except KeyboardInterrupt:
        logger.info("Application interrupted by user.")
        sys.exit(0)


if __name__ == '__main__':
    main()