"""
Utility for sending escalation emails using Gmail API.
This module provides functions to send emails to the appropriate department
when a ticket needs to be escalated.
"""

import os
import base64
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import Dict, List, Any, Optional
import logging
from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger("ticketing_system")

# Gmail API configuration
GMAIL_CLIENT_ID = os.getenv("GMAIL_CLIENT_ID")
GMAIL_CLIENT_SECRET = os.getenv("GMAIL_CLIENT_SECRET")
GMAIL_REFRESH_TOKEN = os.getenv("GMAIL_REFRESH_TOKEN")
ESCALATION_EMAIL = os.getenv("ESCALATION_EMAIL")

# Department email mapping
DEPARTMENT_EMAILS = {
    "IT": os.getenv("DEPARTMENT_EMAIL_IT"),
    "HR": os.getenv("DEPARTMENT_EMAIL_HR"),
    "System Support": os.getenv("DEPARTMENT_EMAIL_SYSTEM_SUPPORT")
}

# Default escalation email
ESCALATION_EMAIL = os.getenv("ESCALATION_EMAIL")

def get_gmail_service():
    """
    Create and return a Gmail API service instance.
    
    Returns:
        Gmail API service instance or None if error
    """
    try:
        # Check if credentials are available
        if not all([GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN]):
            logger.error("Gmail API credentials not configured")
            return None
        
        # Create credentials
        creds = Credentials(
            None,
            refresh_token=GMAIL_REFRESH_TOKEN,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=GMAIL_CLIENT_ID,
            client_secret=GMAIL_CLIENT_SECRET,
        )
        
        # Build the Gmail service
        service = build("gmail", "v1", credentials=creds)
        return service
    
    except Exception as e:
        logger.error(f"Error creating Gmail service: {str(e)}")
        return None

def send_escalation_email(
    ticket_id: str,
    ticket_title: str,
    ticket_content: str,
    department: str,
    reason: str,
    meeting_recommendation: str = "",
    custom_email: str = None
) -> bool:
    """
    Send an escalation email to the appropriate department.
    
    Args:
        ticket_id: The ticket ID
        ticket_title: The ticket title
        ticket_content: The ticket content/description
        department: The department to escalate to
        reason: The reason for escalation
        meeting_recommendation: Optional meeting recommendation
        
    Returns:
        Boolean indicating if the email was sent successfully
    """
    try:
        # Get Gmail service
        service = get_gmail_service()
        if not service:
            logger.warning("Gmail service not available, skipping email escalation")
            return False
        
        # Get recipient email - use custom email if provided
        recipient = custom_email or DEPARTMENT_EMAILS.get(department, ESCALATION_EMAIL)
        
        # Create message
        message = MIMEMultipart()
        message["to"] = recipient
        message["subject"] = f"[ESCALATION] Ticket: {ticket_id} - {ticket_title}"
        
        # Create email body
        body = f"""
        <html>
        <body>
            <h2>Ticket Escalation Notification</h2>
            <p><strong>Ticket ID:</strong> {ticket_id}</p>
            <p><strong>Title:</strong> {ticket_title}</p>
            <p><strong>Department:</strong> {department}</p>
            <p><strong>Reason for Escalation:</strong> {reason}</p>
            
            <h3>Ticket Content:</h3>
            <p>{ticket_content}</p>
            
            {'<h3>Meeting Recommendation:</h3><p>' + meeting_recommendation + '</p>' if meeting_recommendation else ''}
            
            <p>Please review this ticket as soon as possible.</p>
            <p>You can access the ticket at: <a href="http://localhost:3000/ticket/{ticket_id}">Ticket Details</a></p>
        </body>
        </html>
        """
        
        # Attach body to message
        message.attach(MIMEText(body, "html"))
        
        # Encode message
        encoded_message = base64.urlsafe_b64encode(message.as_bytes()).decode()
        
        # Send message
        send_message = service.users().messages().send(
            userId="me",
            body={"raw": encoded_message}
        ).execute()
        
        logger.info(f"Escalation email sent for ticket {ticket_id} to {recipient}")
        return True
    
    except HttpError as error:
        logger.error(f"HTTP error sending escalation email: {error}")
        return False
    
    except Exception as e:
        logger.error(f"Error sending escalation email: {str(e)}")
        return False

def is_email_configured() -> bool:
    """
    Check if email service is properly configured.
    
    Returns:
        Boolean indicating if email service is configured
    """
    return all([GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET, GMAIL_REFRESH_TOKEN, ESCALATION_EMAIL]) and \
           GMAIL_CLIENT_ID != "your_gmail_client_id_here"

# Legacy function for backward compatibility
def send_escalation_email_legacy(subject, message):
    """Legacy function for backward compatibility"""
    try:
        return send_escalation_email(
            ticket_id="LEGACY",
            ticket_title=subject,
            ticket_content=message,
            department="General",
            reason="Legacy escalation"
        )
    except Exception as e:
        logger.error(f"Error in legacy escalation email: {str(e)}")
        return False