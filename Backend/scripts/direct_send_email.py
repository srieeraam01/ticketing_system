"""
Script to directly send an escalation email for a specific ticket using the email service.
"""
import sys
import os
import logging

# Add the parent directory to the path so we can import app modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.utils.email_service import send_escalation_email
from app.utils.logging_utils import setup_logging

# Set up logging
setup_logging()
logger = logging.getLogger("ticketing_system")

def main():
    """Send an escalation email for the specified ticket."""
    # Ticket details from escalation_events.json
    ticket_id = "TICKET-1760873646829-388"
    ticket_title = "Printer"
    
    # Create HTML email content with clear indication this is user-initiated
    email_content = f"""
    <html>
    <body>
        <h2>USER INITIATED Ticket Escalation</h2>
        <p style="color: red; font-weight: bold;">This escalation was initiated by: USER</p>
        <p><strong>Ticket ID:</strong> {ticket_id}</p>
        <p><strong>Title:</strong> {ticket_title}</p>
        <p><strong>Department:</strong> Technical Support</p>
        <p><strong>Priority:</strong> medium</p>
        
        <h3>Issue Description:</h3>
        <p>The printer in the HR department is offline — can you reconnect it?</p>
        
        <h3>Initial AI Response:</h3>
        <p>Troubleshooting steps were provided for the offline printer including checking network connectivity, power cycling, and verifying print server status.</p>
        
        <h3>Action Required:</h3>
        <p>This ticket has been escalated by the user and requires immediate human attention.</p>
        
        <p>You can access the ticket at: <a href="http://localhost:3000/ticket/{ticket_id}">Ticket Details</a></p>
    </body>
    </html>
    """
    
    try:
        # Send the email directly using the email service
        logger.info(f"Sending escalation email for ticket {ticket_id}")
        success = send_escalation_email(
            ticket_id=ticket_id,
            ticket_title=ticket_title,
            ticket_content=email_content,
            department="Technical Support",
            reason="USER INITIATED escalation - medium priority",
            meeting_recommendation=""
        )
        
        # Log the result
        if success:
            result = f"Email successfully sent for ticket {ticket_id}"
        else:
            result = f"Failed to send email for ticket {ticket_id}"
            
        logger.info(f"Email sending result: {result}")
        print(f"Email sending result: {result}")
        
    except Exception as e:
        logger.error(f"Error sending escalation email: {str(e)}")
        print(f"Error sending escalation email: {str(e)}")

if __name__ == "__main__":
    main()