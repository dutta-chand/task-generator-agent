"""
Autonomous Task Generation Agent - Main Application
Runs a Flask app with integrated APScheduler for manual task generation.
"""

import sys
import logging
from flask import Flask, render_template, jsonify, request

from config.settings import Config
from database.connection import DatabaseManager
from scheduler.daily_scheduler import DailyTaskScheduler
from utils.logger import setup_logger


def create_app():
    """Factory function to create Flask app."""
    app = Flask(__name__, template_folder='templates')
    app.config.from_object(Config)
    return app


def main():
    """Application entry point."""
    # Setup logging
    global logger
    logger = setup_logger("TaskGenerationAgent")
    
    logger.info("Starting Autonomous Task Generation Agent...")
    
    # Verify database connectivity
    try:
        db_manager = DatabaseManager()
        db_manager.test_connection()
        logger.info("[ok] Database connection successful")
    except Exception as e:
        logger.error(f"✗ Database connection failed: {e}")
        sys.exit(1)
    
    # Create Flask app
    app = create_app()
    
    # Initialize task scheduler service (for on-demand execution)
    task_scheduler = DailyTaskScheduler()
    
    logger.info("[ok] Task scheduler service initialized")
    logger.info("[ok] Agent is running on http://127.0.0.1:5000")
    logger.info("[ok] Access the web interface to manually generate tasks")
    
    # Frontend route - serve the task generation UI
    @app.route('/', methods=['GET'])
    def index():
        """Serve the task generation frontend."""
        return render_template('index.html')
    
    # Health check route
    @app.route('/health', methods=['GET'])
    def health():
        """Health check endpoint."""
        return jsonify({'status': 'ok', 'service': 'task_generation_agent'}), 200
    
    # API endpoint for manual task generation
    @app.route('/api/generate-tasks', methods=['POST'])
    def api_generate_tasks():
        """
        API endpoint to manually trigger task generation.
        Executes the same pipeline as the scheduler.
        """
        try:
            logger.info("Manual task generation requested via API")
            
            # Execute task generation using existing scheduler logic
            result = task_scheduler.run()
            
            # Return the result as JSON
            return jsonify(result), 200
        
        except Exception as e:
            logger.error(f"Error during manual task generation: {e}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    # Run Flask app
    try:
        app.run(host='127.0.0.1', port=5000, debug=True, use_reloader=False)
    except KeyboardInterrupt:
        logger.info("Application interrupted by user.")
        sys.exit(0)


if __name__ == '__main__':
    main()