"""
Utility for logging escalation events to a separate file for debugging and tracking.
"""

import os
import json
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional

# Configure logging
logger = logging.getLogger("ticketing_system")

# Path to the escalation events storage file
ESCALATION_EVENTS_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                     "tickets", "escalation_events.json")

def log_escalation_event(ticket_id: str, event_type: str, details: Dict[str, Any]) -> None:
    """
    Log an escalation event to the escalation_events.json file.
    
    Args:
        ticket_id: The ID of the ticket being escalated
        event_type: The type of escalation event (e.g., 'evaluation', 'decision', 'email_sent')
        details: Additional details about the escalation event
    """
    try:
        # Create event object
        event = {
            "timestamp": datetime.now().isoformat(),
            "ticket_id": ticket_id,
            "event_type": event_type,
            "details": details
        }
        
        # Log to console for debugging
        logger.info(f"[ESCALATION_EVENT] {event_type} for ticket {ticket_id}: {json.dumps(details)}")
        
        # Load existing events
        events = load_escalation_events()
        
        # Add new event
        events["escalation_events"].append(event)
        
        # Save updated events
        with open(ESCALATION_EVENTS_FILE, 'w') as f:
            json.dump(events, f, indent=2)
            
    except Exception as e:
        logger.error(f"Error logging escalation event: {str(e)}")

def load_escalation_events() -> Dict[str, List[Dict[str, Any]]]:
    """
    Load escalation events from the storage file.
    
    Returns:
        Dictionary containing the escalation events
    """
    try:
        if not os.path.exists(ESCALATION_EVENTS_FILE):
            # Create the file with an empty events list if it doesn't exist
            events = {"escalation_events": []}
            with open(ESCALATION_EVENTS_FILE, 'w') as f:
                json.dump(events, f, indent=2)
            return events
            
        with open(ESCALATION_EVENTS_FILE, 'r') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading escalation events: {str(e)}")
        return {"escalation_events": []}

def get_escalation_events_for_ticket(ticket_id: str) -> List[Dict[str, Any]]:
    """
    Get all escalation events for a specific ticket.
    
    Args:
        ticket_id: The ID of the ticket
        
    Returns:
        List of escalation events for the ticket
    """
    try:
        events = load_escalation_events()
        return [event for event in events["escalation_events"] if event["ticket_id"] == ticket_id]
    except Exception as e:
        logger.error(f"Error getting escalation events for ticket {ticket_id}: {str(e)}")
        return []