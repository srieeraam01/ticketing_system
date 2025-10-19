"""
Escalation Agent
Responsible for escalating complex tickets via Gmail
"""
from crewai import Agent
from langchain_openai import ChatOpenAI
from langchain.tools import tool
import os
from datetime import datetime, timedelta
from app.utils.email_service import send_escalation_email

class EscalationAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        self.escalation_email = os.getenv("ESCALATION_EMAIL", "srautomatex@gmail.com")
    
    def _get_sla_deadline(self, priority):
        """
        Calculate SLA deadline based on ticket priority:
        - High: 24 hours
        - Medium: 3 days
        - Low: 5 days
        """
        now = datetime.now()
        if priority.lower() == "high":
            return (now + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M")
        elif priority.lower() == "medium":
            return (now + timedelta(days=3)).strftime("%Y-%m-%d %H:%M")
        else:  # Low or any other priority
            return (now + timedelta(days=5)).strftime("%Y-%m-%d %H:%M")
    
    @tool
    def draft_escalation_email(self, ticket_id: str, ticket_title: str, ticket_content: str, 
                  department: str, priority: str, ai_response: str = "", 
                  escalation_source: str = "system") -> str:
        """
        Draft an escalation email for the admin with context and SLA information.
        
        Args:
            ticket_id: The ID of the ticket being escalated
            ticket_title: The title of the ticket
            ticket_content: The content/description of the ticket
            department: The department the ticket is assigned to
            priority: The priority of the ticket (high, medium, low)
            ai_response: The initial solution provided by the AI
            escalation_source: Who initiated the escalation ("system" or "user")
            
        Returns:
            The drafted email content
        """
        sla_deadline = self._get_sla_deadline(priority)
        
        # Set escalation type message based on source
        escalation_type = "USER INITIATED" if escalation_source == "user" else "SYSTEM INITIATED"
        
        # Create a detailed email with context, initial solution, and SLA
        email_content = f"""
        <html>
        <body>
            <h2>{escalation_type} Ticket Escalation</h2>
            <p style="color: red; font-weight: bold;">This escalation was initiated by: {escalation_source.upper()}</p>
            <p><strong>Ticket ID:</strong> {ticket_id}</p>
            <p><strong>Title:</strong> {ticket_title}</p>
            <p><strong>Department:</strong> {department}</p>
            <p><strong>Priority:</strong> {priority}</p>
            <p><strong>SLA Deadline:</strong> {sla_deadline}</p>
            
            <h3>Issue Description:</h3>
            <p>{ticket_content}</p>
            
            <h3>Initial AI Response:</h3>
            <p>{ai_response}</p>
            
            <h3>Action Required:</h3>
            <p>This ticket has been escalated and requires human attention. Please review and respond according to the SLA deadline.</p>
            
            <p>You can access the ticket at: <a href="http://localhost:3000/ticket/{ticket_id}">Ticket Details</a></p>
        </body>
        </html>
        """
        
        return email_content
        
    @tool
    def send_gmail(self, ticket_id: str, ticket_title: str, ticket_content: str, 
                  department: str, priority: str, ai_response: str = "", 
                  escalation_source: str = "system") -> str:
        """
        Send an escalation email via Gmail to the admin.
        
        Args:
            ticket_id: The ID of the ticket being escalated
            ticket_title: The title of the ticket
            ticket_content: The content/description of the ticket
            department: The department the ticket is assigned to
            priority: The priority of the ticket (high, medium, low)
            ai_response: The initial solution provided by the AI
            escalation_source: Who initiated the escalation ("system" or "user")
            
        Returns:
            A string indicating whether the email was sent successfully
        """
        # First draft the email content with context and SLA
        email_content = self.draft_escalation_email(
            ticket_id=ticket_id,
            ticket_title=ticket_title,
            ticket_content=ticket_content,
            department=department,
            priority=priority,
            ai_response=ai_response,
            escalation_source=escalation_source
        )
        
        # Then send the email
        reason = f"USER INITIATED escalation - {priority} priority" if escalation_source == "user" else f"SYSTEM escalation - {priority} priority"
        success = send_escalation_email(
            ticket_id=ticket_id,
            ticket_title=ticket_title,
            ticket_content=email_content,
            department=department,
            reason=reason,
            meeting_recommendation=""
        )
        
        if success:
            return f"Email successfully sent to {self.escalation_email} regarding ticket {ticket_id}"
        else:
            return f"Failed to send email for ticket {ticket_id}. Please check email configuration."
        
    def create(self):
        return Agent(
            role="Ticket Escalation Specialist",
            goal="Escalate complex or high-priority tickets to the appropriate administrator",
            backstory=f"""You are responsible for escalating tickets that need human attention.
            You draft detailed escalation emails to {self.escalation_email} with all relevant context.
            You ensure that critical issues receive immediate attention and include SLA deadlines based on priority:
            - High priority: 24 hours
            - Medium priority: 3 days
            - Low priority: 5 days""",
            verbose=True,
            llm=self.llm,
            tools=[self.draft_escalation_email, self.send_gmail],
            allow_delegation=False
        )