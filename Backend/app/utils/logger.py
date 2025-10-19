import logging
import sys
import json
import time
from datetime import datetime
import os
from pathlib import Path
import threading

# Create logs directory if it doesn't exist
logs_dir = Path(__file__).parent.parent.parent / "logs"
logs_dir.mkdir(exist_ok=True)

# Configure logging
def setup_logger():
    logger = logging.getLogger("ticketing_system")
    logger.setLevel(logging.DEBUG)
    
    # Create formatters
    console_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    file_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)s | %(name)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(console_formatter)
    
    # File handler - daily log file
    today = datetime.now().strftime('%Y-%m-%d')
    file_handler = logging.FileHandler(
        logs_dir / f"ticketing_system_{today}.log",
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(file_formatter)
    
    # Add handlers
    logger.addHandler(console_handler)
    logger.addHandler(file_handler)
    
    return logger

# Create logger instance
logger = setup_logger()

# Thread-local storage for request context
thread_local = threading.local()

def set_request_context(request_id, ticket_id=None):
    """Set request context for the current thread"""
    thread_local.request_id = request_id
    if ticket_id:
        thread_local.ticket_id = ticket_id

def get_request_context():
    """Get request context for the current thread"""
    request_id = getattr(thread_local, 'request_id', 'unknown')
    ticket_id = getattr(thread_local, 'ticket_id', None)
    return request_id, ticket_id

# Helper functions for structured logging
def log_request(request_id, method, path, data=None):
    """Log incoming request details"""
    set_request_context(request_id)
    log_data = {
        "request_id": request_id,
        "method": method,
        "path": path,
        "timestamp": time.time(),
        "data": data
    }
    logger.info(f"REQUEST [{request_id}]: {method} {path}")
    logger.debug(f"REQUEST DETAILS [{request_id}]: {json.dumps(log_data)}")

def log_response(request_id, status_code, data=None, processing_time=None):
    """Log outgoing response details"""
    log_data = {
        "request_id": request_id,
        "status_code": status_code,
        "processing_time_ms": processing_time,
        "timestamp": time.time(),
        "data": data
    }
    logger.info(f"RESPONSE [{request_id}]: Status {status_code} (Time: {processing_time}ms)")
    logger.debug(f"RESPONSE DETAILS [{request_id}]: {json.dumps(log_data)}")

def log_error(request_id, error, context=None):
    """Log error details"""
    log_data = {
        "request_id": request_id,
        "error": str(error),
        "context": context,
        "timestamp": time.time()
    }
    logger.error(f"ERROR [{request_id}]: {str(error)}")
    logger.debug(f"ERROR DETAILS [{request_id}]: {json.dumps(log_data)}")

def log_processing(request_id, message, data=None):
    """Log processing steps"""
    if data:
        logger.info(f"PROCESSING [{request_id}]: {message} - {json.dumps(data)}")
    else:
        logger.info(f"PROCESSING [{request_id}]: {message}")

def log_agent_action(agent_name, action, ticket_id=None, details=None):
    """Log agent actions with detailed information"""
    request_id, context_ticket_id = get_request_context()
    ticket_id = ticket_id or context_ticket_id
    
    ticket_info = f" | Ticket: {ticket_id}" if ticket_id else ""
    
    if details:
        logger.info(f"AGENT [{agent_name}]{ticket_info}: {action} - {json.dumps(details)}")
    else:
        logger.info(f"AGENT [{agent_name}]{ticket_info}: {action}")
    
    # Log detailed debug information
    log_data = {
        "timestamp": time.time(),
        "agent": agent_name,
        "action": action,
        "ticket_id": ticket_id,
        "request_id": request_id,
        "details": details
    }
    logger.debug(f"AGENT DETAILS [{agent_name}]: {json.dumps(log_data)}")

def log_crew_action(crew_name, action, ticket_id=None, details=None):
    """Log crew actions with detailed information"""
    request_id, context_ticket_id = get_request_context()
    ticket_id = ticket_id or context_ticket_id
    
    ticket_info = f" | Ticket: {ticket_id}" if ticket_id else ""
    
    if details:
        logger.info(f"CREW [{crew_name}]{ticket_info}: {action} - {json.dumps(details)}")
    else:
        logger.info(f"CREW [{crew_name}]{ticket_info}: {action}")
    
    # Log detailed debug information
    log_data = {
        "timestamp": time.time(),
        "crew": crew_name,
        "action": action,
        "ticket_id": ticket_id,
        "request_id": request_id,
        "details": details
    }
    logger.debug(f"CREW DETAILS [{crew_name}]: {json.dumps(log_data)}")

def log_escalation(ticket_id, reason, details=None):
    """Log ticket escalation events"""
    request_id, _ = get_request_context()
    
    logger.warning(f"ESCALATION [Ticket: {ticket_id}]: {reason}")
    
    # Log detailed debug information
    log_data = {
        "timestamp": time.time(),
        "ticket_id": ticket_id,
        "request_id": request_id,
        "reason": reason,
        "details": details
    }
    logger.debug(f"ESCALATION DETAILS [Ticket: {ticket_id}]: {json.dumps(log_data)}")

def log_collaboration(agents, action, ticket_id=None, details=None):
    """Log collaboration between multiple agents"""
    request_id, context_ticket_id = get_request_context()
    ticket_id = ticket_id or context_ticket_id
    
    ticket_info = f" | Ticket: {ticket_id}" if ticket_id else ""
    agents_str = ", ".join(agents)
    
    if details:
        logger.info(f"COLLABORATION [{agents_str}]{ticket_info}: {action} - {json.dumps(details)}")
    else:
        logger.info(f"COLLABORATION [{agents_str}]{ticket_info}: {action}")
    
    # Log detailed debug information
    log_data = {
        "timestamp": time.time(),
        "agents": agents,
        "action": action,
        "ticket_id": ticket_id,
        "request_id": request_id,
        "details": details
    }
    logger.debug(f"COLLABORATION DETAILS [{agents_str}]: {json.dumps(log_data)}")