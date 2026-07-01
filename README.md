# Task Generation Agent

An autonomous AI-powered system that analyzes customer conversations and automatically generates actionable follow-up tasks using the Groq LLM API.

## Overview

The Task Generation Agent reads customer conversation history from a MySQL database, uses AI to understand customer intent and identify unresolved issues, and generates specific business tasks with assigned priorities. Tasks can be generated on-demand via a web interface or scheduled for automatic execution.

## Features

- **Web-Based Interface**: Simple, responsive UI for on-demand task generation
- **AI-Powered Analysis**: Uses Groq API (Mixtral 8x7b) for intelligent task generation
- **Duplicate Prevention**: Conversation hashing prevents regenerating tasks for unchanged conversations
- **Soft Delete Support**: Properly handles soft-deleted records in the database
- **Flexible Execution**: Generate tasks manually via UI or configure for scheduled execution
- **Comprehensive Logging**: Detailed logs to `logs/task_generation_agent.log`
- **Error Resilience**: Gracefully handles failures without stopping the pipeline
- **Connection Pooling**: Efficient MySQL connection management with automatic recycling

## System Requirements

- Python 3.11 or higher
- MySQL 5.7 or higher
- Internet connection (for Groq API)
- 512MB RAM minimum
- 100MB disk space

## Installation

### 1. Clone or Extract Project

```bash
cd ~/task-generation-agent
```

### 2. Create Virtual Environment

```bash
# Linux/macOS
python3 -m venv venv
source venv/bin/activate

# Windows
python -m venv venv
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Copy example configuration
cp .env.example .env

# Edit with your credentials
nano .env
```

#### Required Configuration

```env
# MySQL Database
MYSQL_HOST=localhost
MYSQL_PORT=3306
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=leads

# Groq API (get key from https://console.groq.com)
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=mixtral-8x7b-32768
GROQ_TIMEOUT=30
GROQ_MAX_RETRIES=3
GROQ_RETRY_DELAY=2

# Task Generation
MAX_TASKS_PER_CUSTOMER=5
MIN_CONVERSATION_LENGTH=2

# Logging
LOG_LEVEL=INFO

# Environment
FLASK_ENV=production
```

### 5. Verify Database

Ensure the following exist in MySQL:

```bash
mysql -h localhost -u root -p leads

# In MySQL prompt:
SHOW TABLES;
DESCRIBE tbl_comments;
```

The `tbl_comments` table must have these columns:

```
id              INT PRIMARY KEY
comments_id     INT
contact_id      INT
comments        TEXT
added_by        VARCHAR(100)
status          VARCHAR(50)
deleted         INT
created         DATETIME
```

### 6. Start the Application

```bash
python app.py
```

Expected output:

```
Starting Autonomous Task Generation Agent...
[ok] Database connection successful
[ok] Task scheduler service initialized
[ok] Agent is running on http://127.0.0.1:5000
[ok] Access the web interface to manually generate tasks
```

## Usage

### Web Interface

Open your browser and navigate to:

```
http://127.0.0.1:5000
```

**Features:**
- **Generate Tasks Button**: Click to manually trigger task generation
- **Output Panel**: Displays generated tasks with titles, descriptions, and priorities
- **Status Messages**: Shows progress and any errors
- **Formatted Display**: Tasks grouped by contact with color-coded priorities

### API Endpoint

Trigger task generation programmatically:

```bash
curl -X POST http://127.0.0.1:5000/api/generate-tasks \
  -H "Content-Type: application/json"
```

**Response (Success):**

```json
{
  "success": true,
  "generated_tasks": [
    {
      "customer": "Contact 12345",
      "title": "Follow up on payment plan",
      "description": "Customer requested alternative payment options for invoice #INV-2024-001",
      "priority": "high"
    }
  ],
  "stats": {
    "total_customers": 1,
    "processed": 1,
    "skipped": 0,
    "tasks_generated": 1,
    "errors": 0
  }
}
```

**Response (Error):**

```json
{
  "success": false,
  "error": "Groq service is not available"
}
```

### Health Check

```bash
curl http://127.0.0.1:5000/health
```

Response:

```json
{"status": "ok", "service": "task_generation_agent"}
```

## Architecture

### Project Structure

```
task_generation_agent/
├── app.py                          # Flask app with API endpoints
├── requirements.txt                # Python dependencies
├── .env.example                    # Environment variables template
├── README.md                       # This file
│
├── templates/
│   └── index.html                 # Web interface
│
├── config/
│   └── settings.py                # Configuration management
│
├── database/
│   ├── connection.py              # MySQL connection pooling
│   └── models.py                  # SQLAlchemy ORM models
│
├── services/
│   ├── comment_service.py         # Comment CRUD operations
│   ├── conversation_service.py    # Conversation context building
│   ├── task_service.py            # Task validation and processing
│   └── groq_service.py            # Groq API integration
│
├── scheduler/
│   └── daily_scheduler.py         # Task generation orchestration
│
├── utils/
│   ├── logger.py                  # Logging configuration
│   ├── validators.py              # Data validation
│   └── helpers.py                 # Utility functions
│
└── logs/
    └── task_generation_agent.log  # Application logs
```

### Workflow

```
User clicks "Generate Tasks"
         ↓
    API endpoint receives request
         ↓
    Scheduler.run() executes
         ↓
    Fetch all customer contacts
         ↓
    For each contact:
      ├─ Get conversation history
      ├─ Filter out AI-generated tasks
      ├─ Build conversation context
      ├─ Check for duplicate generation
      ├─ Send to Groq API
      ├─ Validate responses
      ├─ Save tasks to database
      └─ Collect results
         ↓
    Return JSON with generated tasks
         ↓
    Frontend displays results
```

## Database Schema

### tbl_comments Table

| Column | Type | Purpose |
|--------|------|---------|
| id | INT | Primary key |
| comments_id | INT | Optional reference ID |
| contact_id | INT | Customer/contact identifier |
| comments | TEXT | Comment or task content |
| added_by | VARCHAR(100) | Author of the comment |
| status | VARCHAR(50) | Type: 'customer_comment' or 'ai_generated_task' |
| deleted | INT | Soft delete flag (0=active, 1=deleted) |
| created | DATETIME | Timestamp of creation |

## Services

### Comment Service

Manages reading and writing comments from/to the database.

**Methods:**
- `get_customer_comments(contact_id)` - Fetch all non-deleted comments for a contact
- `get_all_customers()` - Get all unique contact IDs with comments
- `get_ai_generated_tasks(contact_id)` - Fetch previously generated AI tasks
- `save_task(...)` - Save a new generated task to database
- `get_customer_comment_count(contact_id)` - Get comment count for a contact

### Conversation Service

Builds conversation context from comment history for LLM processing.

**Methods:**
- `build_conversation_context(comments)` - Build formatted conversation text with hash
- `hash_conversation(text)` - Generate SHA256 hash for duplicate detection
- `has_tasks_for_conversation(tasks, hash)` - Check if tasks exist for conversation
- `extract_conversation_hash(text)` - Extract hash from task comment

### Task Service

Validates and processes generated tasks.

**Methods:**
- `validate_task(task_dict)` - Validate single task structure and fields
- `validate_tasks(tasks_list)` - Validate list of tasks
- `filter_tasks_by_max(tasks, max)` - Limit tasks per customer
- `prioritize_tasks(tasks)` - Sort by priority (high → medium → low)

### Groq Service

Handles LLM communication with error handling and retry logic.

**Methods:**
- `generate_tasks(conversation)` - Send conversation to Groq, get task list
- Returns: (success, tasks_list, error_message)
- Implements: Retry logic, rate limit handling, JSON validation

## Configuration Options

### Environment Variables

#### Database
- `MYSQL_HOST` (default: localhost)
- `MYSQL_PORT` (default: 3306)
- `MYSQL_USER` (required)
- `MYSQL_PASSWORD` (required)
- `MYSQL_DATABASE` (default: leads)

#### Groq API
- `GROQ_API_KEY` (required)
- `GROQ_MODEL` (default: mixtral-8x7b-32768)
- `GROQ_TIMEOUT` (default: 30 seconds)
- `GROQ_MAX_RETRIES` (default: 3)
- `GROQ_RETRY_DELAY` (default: 2 seconds)

#### Task Generation
- `MAX_TASKS_PER_CUSTOMER` (default: 5)
- `MIN_CONVERSATION_LENGTH` (default: 2 comments minimum)

#### Logging
- `LOG_LEVEL` (DEBUG, INFO, WARNING, ERROR) (default: INFO)

#### Flask
- `FLASK_ENV` (production, development) (default: production)

## Logging

### Log File

All events are logged to `logs/task_generation_agent.log` with:
- Rotating file handler (10MB per file, 5 backups)
- Console output for real-time monitoring
- Timestamp, logger name, level, and message

### View Logs

```bash
# Real-time monitoring
tail -f logs/task_generation_agent.log

# Last 100 lines
tail -100 logs/task_generation_agent.log

# Search for errors
grep ERROR logs/task_generation_agent.log

# Search for specific customer
grep "LEAD_12345" logs/task_generation_agent.log
```

### Log Format

```
2026-06-26 12:47:45 - scheduler.daily_scheduler - INFO - Processing Contact LEAD_17822099318463f17def77b74462fa5d6f81e50c5
2026-06-26 12:47:45 - scheduler.daily_scheduler - INFO - Found 27 comments
2026-06-26 12:47:46 - services.groq_service - INFO - Successfully generated 3 tasks
2026-06-26 12:47:47 - services.comment_service - INFO - Task saved for contact LEAD_17822099318463f17def77b74462fa5d6f81e50c5: Follow up on payment plan
```

## Task Generation Process

### How Tasks Are Generated

1. **Conversation Assembly**
   - Fetches all non-deleted customer comments
   - Filters out AI-generated tasks from previous runs
   - Formats with timestamps and author names

2. **Duplicate Detection**
   - Generates SHA256 hash of conversation
   - Checks if tasks already exist for this exact conversation
   - Skips if conversation hasn't changed

3. **LLM Processing**
   - Sends conversation to Groq API
   - System prompt instructs AI to identify:
     - Unresolved customer issues
     - Pending actions
     - Follow-up opportunities
   - Requests structured JSON response

4. **Validation**
   - Validates response JSON structure
   - Checks task fields (title, description, priority)
   - Enforces length limits
   - Ensures priority is high/medium/low

5. **Prioritization & Limiting**
   - Sorts tasks by priority
   - Limits to MAX_TASKS_PER_CUSTOMER
   - High priority tasks appear first

6. **Database Save**
   - Stores task in tbl_comments
   - Sets status='ai_generated_task'
   - Includes conversation hash
   - Marks with AI_TaskGenerator author

### What Makes a Good Task

Generated tasks are:
- **Concise**: Clear, actionable title
- **Specific**: Not generic ("Follow up" vs "Call customer about invoice")
- **Evidence-Based**: Derived from conversation, never invented
- **Prioritized**: High/Medium/Low based on urgency
- **Complete**: Always has title, description, and priority

## Troubleshooting

### Database Connection Error

```
✗ Database connection failed: ...
```

**Solution:**
- Verify MySQL is running
- Check credentials in `.env`
- Confirm database `leads` exists
- Test with: `mysql -h localhost -u root -p leads`

### Groq API Error

```
Error: Groq service is not available
```

**Solution:**
- Verify API key in `.env` is correct
- Check Groq account has quota remaining
- Test connectivity: `ping api.groq.com`
- Check `GROQ_TIMEOUT` value

### No Tasks Generated

**Common Causes:**
- Insufficient conversation history (MIN_CONVERSATION_LENGTH)
- Tasks already generated for this conversation (duplicate detection)
- Groq API returned empty response
- Validation rejected all tasks

**Debug:**
- Check logs for specific customer
- Verify conversation has enough comments
- Review Groq API response in logs

### AttributeError: 'Comment' object has no attribute 'comment_text'

**Cause:** Old SQLAlchemy metadata cached

**Solution:**
```bash
# Clear Python cache
find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null
find . -type f -name "*.pyc" -delete 2>/dev/null

# Recreate virtual environment if needed
deactivate
rm -rf venv
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Restart application
python app.py
```

### Port 5000 Already in Use

```bash
# Find process using port 5000
lsof -i :5000  # macOS/Linux
netstat -ano | findstr :5000  # Windows

# Kill the process
kill -9 <PID>  # macOS/Linux
taskkill /PID <PID> /F  # Windows

# Or use different port in app.py line: app.run(..., port=5001, ...)
```

## Performance Optimization

### For Large Customer Base

1. **Increase Connection Pool Size**
   ```python
   # In config/settings.py
   'pool_size': 20  # Increase from 10
   'max_overflow': 40  # Increase from 20
   ```

2. **Adjust Task Limits**
   ```env
   MAX_TASKS_PER_CUSTOMER=3
   MIN_CONVERSATION_LENGTH=1
   ```

3. **Optimize API Timeout**
   ```env
   GROQ_TIMEOUT=60
   GROQ_MAX_RETRIES=2
   ```

## Deployment

### Production Checklist

- [ ] MySQL backups configured
- [ ] `.env` file secured (not in git)
- [ ] `FLASK_ENV=production` set
- [ ] `LOG_LEVEL=INFO` (not DEBUG)
- [ ] Logs directory writable
- [ ] Groq API key validated
- [ ] Database connection tested
- [ ] Firewall allows port 5000 (or reverse proxy)

### Running as Service (Linux/systemd)

Create `/etc/systemd/system/task-generator.service`:

```ini
[Unit]
Description=Task Generation Agent
After=network.target mysql.service

[Service]
Type=simple
User=www-data
WorkingDirectory=/path/to/task_generation_agent
Environment="PATH=/path/to/task_generation_agent/venv/bin"
ExecStart=/path/to/task_generation_agent/venv/bin/python app.py
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:

```bash
sudo systemctl daemon-reload
sudo systemctl enable task-generator
sudo systemctl start task-generator
sudo systemctl status task-generator

# View logs
sudo journalctl -u task-generator -f
```

### Running with Gunicorn (Production)

```bash
pip install gunicorn

gunicorn -w 4 -b 127.0.0.1:5000 app:create_app
```

Then use nginx or Apache as reverse proxy.

## Development

### Running in Debug Mode

```bash
export FLASK_ENV=development
python app.py
```

### Testing a Single Customer

```python
python << 'EOF'
from scheduler.daily_scheduler import DailyTaskScheduler

scheduler = DailyTaskScheduler()
result = scheduler.run()
print(result)
EOF
```

### Checking Database

```bash
mysql -h localhost -u root -p leads

SELECT contact_id, COUNT(*) as count FROM tbl_comments 
WHERE deleted=0 GROUP BY contact_id LIMIT 5;

SELECT * FROM tbl_comments 
WHERE status='ai_generated_task' 
ORDER BY created DESC LIMIT 5;
```

## API Reference

### POST /api/generate-tasks

Trigger manual task generation.

**Request:**
```bash
curl -X POST http://127.0.0.1:5000/api/generate-tasks \
  -H "Content-Type: application/json"
```

**Response (Success):**
```json
{
  "success": true,
  "generated_tasks": [
    {
      "customer": "Contact 12345",
      "title": "Task Title",
      "description": "Task Description",
      "priority": "high"
    }
  ],
  "stats": {
    "total_customers": 5,
    "processed": 5,
    "skipped": 0,
    "tasks_generated": 8,
    "errors": 0
  }
}
```

**Response (Error):**
```json
{
  "success": false,
  "error": "Error message describing what went wrong"
}
```

**HTTP Status Codes:**
- 200: Success (check success field in JSON)
- 500: Server error (check error field)

### GET /health

Health check endpoint.

**Request:**
```bash
curl http://127.0.0.1:5000/health
```

**Response:**
```json
{
  "status": "ok",
  "service": "task_generation_agent"
}
```

**HTTP Status:**
- 200: Service is healthy

### GET /

Web interface homepage.

**Response:** HTML page with task generation UI

**Browser:** http://127.0.0.1:5000

## Support & Troubleshooting

### Check Application Status

```bash
# Verify process is running
ps aux | grep python

# Check if port is listening
netstat -tlnp | grep 5000

# Test API endpoint
curl http://127.0.0.1:5000/health
```

### Review Detailed Logs

```bash
# All errors in last hour
grep ERROR logs/task_generation_agent.log | tail -50

# Follow live logs
tail -f logs/task_generation_agent.log

# Search specific date
grep "2026-06-26" logs/task_generation_agent.log
```

## License

Proprietary - Task Generation Agent

## Version

1.0.0 (June 2026)

---

**For issues or questions, check the logs first:** `logs/task_generation_agent.log`