"""
Task definitions for the CrewAI ticketing system
"""
from crewai import Task

class TicketTasks:
    @staticmethod
    def classify_ticket(agent, ticket_data):
        """Create a task for classifying a ticket"""
        return Task(
            description=f"""
            Analyze the following support ticket and classify it into one of these categories:
            - Hardware: Issues with physical devices, peripherals, etc.
            - Software: Issues with applications, operating systems, etc.
            - Network: Issues with connectivity, VPN, internet access, etc.
            - Access: Issues with permissions, accounts, passwords, etc.
            
            Ticket Title: {ticket_data.get('title', 'No title provided')}
            Ticket Description: {ticket_data.get('description', 'No description provided')}
            
            Return only the category name as your final answer.
            """,
            agent=agent,
            expected_output="A single category name: Hardware, Software, Network, or Access"
        )
    
    @staticmethod
    def analyze_ticket(agent, ticket_data, category):
        """Create a task for analyzing a ticket based on its category"""
        return Task(
            description=f"""
            Analyze the following {category} support ticket in detail:
            
            Ticket Title: {ticket_data.get('title', 'No title provided')}
            Ticket Description: {ticket_data.get('description', 'No description provided')}
            
            Provide a detailed analysis including:
            1. Root cause of the issue
            2. Potential impact on the user/system
            3. Recommended troubleshooting steps
            4. Priority level (Low, Medium, High, Critical)
            """,
            agent=agent,
            expected_output="A detailed analysis with root cause, impact, troubleshooting steps, and priority level"
        )
    
    @staticmethod
    def draft_response(agent, ticket_data, analysis):
        """Create a task for drafting a response to a ticket"""
        return Task(
            description=f"""
            Draft a detailed response to the following support ticket:
            
            Ticket Title: {ticket_data.get('title', 'No title provided')}
            Ticket Description: {ticket_data.get('description', 'No description provided')}
            
            Analysis: {analysis}
            
            Your response should:
            1. Acknowledge the issue
            2. Provide clear troubleshooting steps
            3. Explain the root cause in user-friendly terms
            4. Include any necessary follow-up actions
            5. Be professional and empathetic
            """,
            agent=agent,
            expected_output="A complete, professional response to the support ticket"
        )
    
    @staticmethod
    def check_escalation(agent, ticket_data, analysis):
        """Create a task for checking if a ticket needs escalation"""
        return Task(
            description=f"""
            Determine if the following ticket needs escalation to management:
            
            Ticket Title: {ticket_data.get('title', 'No title provided')}
            Ticket Description: {ticket_data.get('description', 'No description provided')}
            
            Analysis: {analysis}
            
            A ticket should be escalated if:
            1. It has Critical priority
            2. It affects multiple users or systems
            3. It involves security breaches
            4. It requires changes to infrastructure
            5. It has been unresolved for over 24 hours
            
            Return YES if escalation is needed, and NO if not.
            """,
            agent=agent,
            expected_output="YES or NO"
        )
    
    @staticmethod
    def prepare_escalation_email(agent, ticket_data, analysis):
        """Create a task for preparing an escalation email"""
        return Task(
            description=f"""
            Prepare an escalation email for the following ticket:
            
            Ticket Title: {ticket_data.get('title', 'No title provided')}
            Ticket Description: {ticket_data.get('description', 'No description provided')}
            
            Analysis: {analysis}
            
            Your email should include:
            1. A clear subject line with ticket ID and brief issue description
            2. Summary of the issue
            3. Actions taken so far
            4. Reason for escalation
            5. Recommended next steps
            6. Level of urgency
            """,
            agent=agent,
            expected_output="A complete escalation email ready to be sent"
        )