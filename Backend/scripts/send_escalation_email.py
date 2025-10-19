"""
Script to send an escalation email for a specific ticket using the EscalationAgent.
"""
import sys
import os
import logging

# Add the parent directory to the path so we can import app modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.agents.escalation_agent import EscalationAgent
from app.utils.logging_utils import setup_logging

# Set up logging
setup_logging()
logger = logging.getLogger("ticketing_system")

def main():
    """Send an escalation email for the specified ticket."""
    # Ticket details from escalation_events.json
    ticket_id = "TICKET-1760873646829-388"
    ticket_title = "Printer"
    ticket_content = "The printer in the HR department is offline — can you reconnect it?"
    department = "Technical Support"
    priority = "medium"
    ai_response = "Troubleshooting steps provided for offline printer"
    
    try:
        # Create escalation agent
        logger.info(f"Creating escalation agent for ticket {ticket_id}")
        escalation_agent = EscalationAgent()
        
        # Send the email with user as the escalation source
        logger.info(f"Sending escalation email for ticket {ticket_id}")
        result = escalation_agent.send_gmail(
            ticket_id=ticket_id,
            ticket_title=ticket_title,
            ticket_content=ticket_content,
            department=department,
            priority=priority,
            ai_response=ai_response,
            escalation_source="user"
        )
        
        # Log the result
        logger.info(f"Email sending result: {result}")
        print(f"Email sending result: {result}")
        
    except Exception as e:
        logger.error(f"Error sending escalation email: {str(e)}")
        print(f"Error sending escalation email: {str(e)}")

if __name__ == "__main__":
    main()