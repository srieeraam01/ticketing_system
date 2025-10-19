from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import random
import time
import traceback
import sys
import os
from datetime import datetime, timedelta
from app.utils.logger import logger, log_processing, log_error
from app.middleware.logging_middleware import LoggingMiddleware
from app.utils.ticket_storage import add_ticket, update_ticket, get_ticket, get_all_tickets, add_agent_interaction
from app.utils.email_service import send_escalation_email, is_email_configured
from app.utils.vector_db import get_knowledge_base_response, initialize_pinecone
from app.utils.crewai_patch import apply_patches

# Apply CrewAI patches for Python 3.9 compatibility
apply_patches()

# Add the parent directory to sys.path to import crew_config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from crew_config import process_ticket_request
 
app = FastAPI()

# Add middlewares
app.add_middleware(LoggingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Allows all origins
    allow_credentials=True,
    allow_methods=["*"],  # Allows all methods
    allow_headers=["*"],  # Allows all headers
)

# Initialize Pinecone vector database
pinecone_initialized, _ = initialize_pinecone()
if not pinecone_initialized:
    logger.warning("Pinecone vector database initialization failed. Agents may not have access to knowledge base.")
 
@app.get("/") 
def root(request: Request): 
    request_id = request.state.request_id
    logger.info(f"Health check request received [{request_id}]")
    return {"status": "CrewAI Backend Running"} 

@app.get("/api/send-escalation-email/{ticket_id}")
async def send_escalation_email_endpoint(ticket_id: str, request: Request):
    request_id = request.state.request_id
    log_processing(request_id, f"Manual escalation email request for ticket {ticket_id}", {})
    
    try:
        # Get ticket details
        ticket = get_ticket(ticket_id)
        if not ticket:
            log_error(request_id, f"Ticket not found: {ticket_id}", {})
            return {"status": "error", "message": "Ticket not found"}
        
        # Calculate SLA deadline based on priority
        priority = ticket.get('priority', 'medium')
        now = datetime.now()
        if priority.lower() == "high":
            sla_deadline = (now + timedelta(hours=24)).strftime("%Y-%m-%d %H:%M")
        elif priority.lower() == "medium":
            sla_deadline = (now + timedelta(days=3)).strftime("%Y-%m-%d %H:%M")
        else:  # Low or any other priority
            sla_deadline = (now + timedelta(days=5)).strftime("%Y-%m-%d %H:%M")
            
        # Format the AI response with proper HTML
        ai_response = ticket.get('aiResponse', '')
        # Replace markdown bold with HTML bold
        ai_response = ai_response.replace('**', '<strong>', 1)
        ai_response = ai_response.replace('**', '</strong>', 1)
        for i in range(ai_response.count('**') // 2):
            ai_response = ai_response.replace('**', '<strong>', 1)
            ai_response = ai_response.replace('**', '</strong>', 1)
        
        # Replace newlines with HTML breaks
        ai_response = ai_response.replace('\n\n', '</p><p>')
        ai_response = ai_response.replace('\n', '<br>')
        
        # Create HTML email content with clear indication this is user-initiated
        email_content = f"""
        <html>
        <head>
            <style>
                body {{ font-family: Arial, sans-serif; line-height: 1.6; color: #333; max-width: 800px; margin: 0 auto; padding: 20px; }}
                h2 {{ color: #d9534f; border-bottom: 2px solid #d9534f; padding-bottom: 10px; }}
                h3 {{ color: #337ab7; margin-top: 20px; border-bottom: 1px solid #eee; padding-bottom: 5px; }}
                .escalation-alert {{ background-color: #f8d7da; border: 1px solid #f5c6cb; color: #721c24; padding: 10px; border-radius: 5px; margin-bottom: 20px; }}
                .ticket-info {{ background-color: #f8f9fa; padding: 15px; border-radius: 5px; margin-bottom: 20px; }}
                .ticket-info p {{ margin: 5px 0; }}
                .sla-info {{ background-color: #d4edda; border: 1px solid #c3e6cb; color: #155724; padding: 10px; border-radius: 5px; margin: 15px 0; }}
                .action-required {{ background-color: #fff3cd; border: 1px solid #ffeeba; color: #856404; padding: 10px; border-radius: 5px; margin: 15px 0; }}
                .ai-response {{ background-color: #e9ecef; padding: 15px; border-radius: 5px; margin-top: 10px; }}
                .ticket-link {{ display: inline-block; background-color: #007bff; color: white; padding: 10px 15px; text-decoration: none; border-radius: 5px; margin-top: 20px; }}
                .ticket-link:hover {{ background-color: #0056b3; }}
            </style>
        </head>
        <body>
            <h2>USER INITIATED Ticket Escalation</h2>
            
            <div class="escalation-alert">
                <p style="font-weight: bold; font-size: 16px;">⚠️ This escalation was initiated by: USER</p>
            </div>
            
            <div class="ticket-info">
                <p><strong>Ticket ID:</strong> {ticket_id}</p>
                <p><strong>Title:</strong> {ticket.get('title', '')}</p>
                <p><strong>Department:</strong> {ticket.get('department', '')}</p>
                <p><strong>Priority:</strong> {priority}</p>
            </div>
            
            <div class="sla-info">
                <p><strong>SLA Deadline:</strong> {sla_deadline}</p>
                <p><strong>Response Required By:</strong> {sla_deadline}</p>
            </div>
            
            <h3>Issue Description:</h3>
            <p>{ticket.get('description', '')}</p>
            
            <h3>Initial AI Response:</h3>
            <div class="ai-response">
                <p>{ai_response}</p>
            </div>
            
            <div class="action-required">
                <h3>Action Required:</h3>
                <p>This ticket has been escalated by the user and requires immediate human attention.</p>
                <p>Please review and respond according to the SLA deadline.</p>
            </div>
            
            <a href="http://localhost:3000/ticket/{ticket_id}" class="ticket-link">View Ticket Details</a>
        </body>
        </html>
        """
        
        # Send the email directly using the email service
        success = send_escalation_email(
            ticket_id=ticket_id,
            ticket_title=ticket.get('title', ''),
            ticket_content=email_content,
            department=ticket.get('department', ''),
            reason="USER INITIATED escalation - manual trigger",
            meeting_recommendation=""
        )
        
        if success:
            log_processing(request_id, f"Escalation email sent for ticket {ticket_id}", {})
            return {"status": "success", "message": "Escalation email sent successfully"}
        else:
            log_error(request_id, f"Failed to send escalation email for ticket {ticket_id}", {})
            return {"status": "error", "message": "Failed to send escalation email"}
            
    except Exception as e:
        error_details = {
            "error": str(e),
            "traceback": traceback.format_exc(),
            "ticket_id": ticket_id
        }
        log_error(request_id, f"Error sending escalation email: {str(e)}", error_details)
        return {"status": "error", "message": f"Error: {str(e)}"}
 
@app.post("/api/ticket") 
async def ticket_api(request: Request): 
    global pinecone_initialized
    request_id = request.state.request_id
    start_time = time.time()
    
    try:
        data = await request.json() 
        query = data.get("query", "")
        title = data.get("title", "")
        frontend_ticket_id = data.get("ticket_id", "")
        max_tokens = data.get("max_tokens", 2000)  # Default to 2000 if not specified
        
        log_processing(request_id, "Processing new ticket submission", {
            "ticket_content": query,
            "token_limit": max_tokens,
            "frontend_ticket_id": frontend_ticket_id
        })
        
        # Create a unique ticket ID if not provided by frontend
        ticket_id = frontend_ticket_id or f"TICKET-{request_id[:8].upper()}"
        
        # Process the ticket using the multi-agent system
        log_processing(request_id, "Starting multi-agent ticket processing workflow")
        
        # Verify Pinecone is initialized before processing
        if not pinecone_initialized:
            logger.warning(f"Pinecone not initialized for ticket {ticket_id}. Attempting to initialize again.")
            pinecone_initialized, _ = initialize_pinecone()
        
        # Process the ticket with the multi-agent system
        crew_result = process_ticket_request(query, ticket_id, title)
        
        # Log the multi-agent processing result
        log_processing(request_id, "Multi-agent processing completed", {
            "category": crew_result.get("category"),
            "department": crew_result.get("department"),
            "status": crew_result.get("status"),
            "needs_escalation": crew_result.get("needs_escalation", False)
        })
        
        # Calculate processing time
        process_time = round((time.time() - start_time) * 1000)
        
        # Create ticket object for storage
        ticket_data = {
            "id": ticket_id,
            "title": title or f"Support Request {ticket_id}",
            "description": query,
            "category": crew_result.get("category", "General Inquiry"),
            "department": crew_result.get("department", "General"),
            "status": crew_result.get("status", "in_progress"),
            "createdAt": datetime.now().isoformat(),
            "updatedAt": datetime.now().isoformat(),
            "aiClassification": crew_result.get("aiClassification", f"This ticket has been classified as {crew_result.get('category', 'General Inquiry')} and assigned to {crew_result.get('department', 'Customer Support')}."),
            "aiResponse": crew_result.get("aiResponse", crew_result.get("response", "")),
            "progress": crew_result.get("progress", "Agent processing request"),
            "processing_time_ms": process_time,
            "needs_escalation": crew_result.get("needs_escalation", False),
            "meeting_recommendation": crew_result.get("meeting_recommendation", ""),
            "agent_interactions": []
        }
        
        # Save ticket to JSON file
        saved_ticket = add_ticket(ticket_data)
        
        if not saved_ticket:
            log_error(request_id, "Failed to save ticket to storage", ticket_data)
        else:
            log_processing(request_id, "Ticket saved to storage", {"ticket_id": ticket_id})
            
            # Record agent interactions from the multi-agent process
            # Classifier agent
            add_agent_interaction(
                ticket_id,
                "Classifier Agent",
                "classify",
                {
                    "category": crew_result.get("category", "General Inquiry"),
                    "department": crew_result.get("department", "Customer Support")
                }
            )
            
            # Department-specific agent
            department = crew_result.get("department", "Customer Support")
            category = crew_result.get("category", "General Inquiry")
            
            # Determine the agent name based on category and department
            if category == "Account/Access" and department == "IAM":
                agent_name = "Account & Access Agent"
            elif department == "Technical Support":
                agent_name = "Technical Support Agent"
            elif "HR" in category or "Policy" in category or department == "HR Department" or department == "HR":
                agent_name = "HR Support Agent"
            elif "System" in category or department == "System Support":
                agent_name = "System Request Agent"
            else:
                agent_name = "General Inquiry Agent"
            
            add_agent_interaction(
                ticket_id,
                agent_name,
                "process",
                {
                    "response": crew_result.get("response", ""),
                    "status": crew_result.get("status", "in_progress"),
                    "progress": crew_result.get("progress", "Agent processing request")
                }
            )
            
            # Drafting agent
            add_agent_interaction(
                ticket_id,
                "Drafting Agent",
                "format",
                {
                    "formatted_response": crew_result.get("aiResponse", crew_result.get("response", ""))
                }
            )
            
            # Escalation agent (if needed)
            if crew_result.get("needs_escalation", False):
                add_agent_interaction(
                    ticket_id,
                    "Escalation Agent",
                    "escalate",
                    {
                        "reason": crew_result.get("reason", crew_result.get("progress", "")),
                        "meeting_recommendation": crew_result.get("meeting_recommendation", ""),
                        "escalation_message": crew_result.get("escalation_message", "If you continue to experience issues, please use the 'Escalate' button to connect with our support team."),
                        "is_sensitive": crew_result.get("is_sensitive", False)
                    }
                )
            else:
                add_agent_interaction(
                    ticket_id,
                    "Escalation Agent",
                    "no_escalation",
                    {
                        "status": crew_result.get("status", "in_progress"),
                        "escalation_message": crew_result.get("escalation_message", "If you need any further assistance, please use the 'Escalate' button to connect with our support team."),
                        "is_sensitive": crew_result.get("is_sensitive", False)
                    }
                )
        
        # Prepare response data with agent interactions
        response_data = {
            "response": crew_result.get("response", ""),
            "category": crew_result.get("category", "General Inquiry"),
            "department": crew_result.get("department", "Customer Support"),
            "status": crew_result.get("status", "in_progress"),
            "processing_time_ms": process_time,
            "ticket_id": ticket_id,
            "aiClassification": ticket_data["aiClassification"],
            "aiResponse": ticket_data["aiResponse"],
            "progress": crew_result.get("progress", "Agent processing request"),
            "needs_escalation": crew_result.get("needs_escalation", False),
            "meeting_recommendation": crew_result.get("meeting_recommendation", ""),
            "agent_interactions": get_ticket(ticket_id).get("agent_interactions", []) if get_ticket(ticket_id) else []
        }
        
        log_processing(request_id, "AI agent response generated", response_data)
        
        return response_data
    except Exception as e:
        error_details = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }
        log_error(request_id, f"Error processing ticket: {str(e)}", error_details)
        raise

@app.get("/api/tickets")
async def get_tickets(request: Request):
    request_id = request.state.request_id
    try:
        tickets = get_all_tickets()
        log_processing(request_id, "Retrieved all tickets", {"count": len(tickets)})
        return {"tickets": tickets}
    except Exception as e:
        error_details = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }
        log_error(request_id, f"Error retrieving tickets: {str(e)}", error_details)
        raise

@app.get("/api/tickets/{ticket_id}")
async def get_ticket_by_id(ticket_id: str, request: Request):
    request_id = request.state.request_id
    try:
        ticket = get_ticket(ticket_id)
        if ticket:
            log_processing(request_id, f"Retrieved ticket {ticket_id}", ticket)
            return ticket
        else:
            log_error(request_id, f"Ticket not found: {ticket_id}", {})
            return {"error": "Ticket not found"}
    except Exception as e:
        error_details = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }
        log_error(request_id, f"Error retrieving ticket: {str(e)}", error_details)
        raise

@app.put("/api/tickets/{ticket_id}")
async def update_ticket_status(ticket_id: str, request: Request):
    request_id = request.state.request_id
    try:
        data = await request.json()
        updates = {
            "status": data.get("status", ""),
            "updatedAt": datetime.now().isoformat()
        }
        
        if "progress" in data:
            updates["progress"] = data["progress"]
            
        if "aiResponse" in data:
            updates["aiResponse"] = data["aiResponse"]
            
        updated_ticket = update_ticket(ticket_id, updates)
        
        if updated_ticket:
            # If the user chose to escalate, send email (if configured)
            if updates.get("status") == "escalated":
                dept = updated_ticket.get("department", updated_ticket.get("category", "IT"))
                title = updated_ticket.get("title", f"Support Request {ticket_id}")
                # Prefer original query/description for email context
                ticket_content = updated_ticket.get("query") or updated_ticket.get("description", "")
                # Get AI response if available
                ai_response = updated_ticket.get("aiResponse", "")
                # Get ticket priority
                priority = updated_ticket.get("priority", "medium")
                
                # Record the user-triggered escalation as an agent interaction
                add_agent_interaction(
                    ticket_id,
                    "Escalation Agent",
                    "escalate",
                    {
                        "reason": "User requested escalation",
                        "priority": priority,
                        "triggered_by": "user"
                    }
                )
                
                # Always attempt to send email for user-initiated escalations
                try:
                    # Import the compatible escalation agent
                    from app.agents.escalation_agent_compat import EscalationAgent
                    from app.utils.escalation_logger import log_escalation_event
                    
                    # Create escalation agent instance
                    escalation_agent = EscalationAgent()
                    
                    # Log the user-initiated escalation event
                    log_escalation_event(ticket_id, "user_initiated_escalation", {
                        "priority": priority,
                        "department": dept
                    })
                    
                    # Use the escalation agent to send the email with context and SLA
                    # Fix: send_gmail is a LangChain tool that expects a single input
                    result = escalation_agent.send_gmail.invoke({
                        "ticket_id": ticket_id,
                        "ticket_title": title,
                        "ticket_content": ticket_content or "",
                        "department": dept,
                        "priority": priority,
                        "ai_response": ai_response
                    })
                    if "successfully" in result:
                        log_processing(request_id, f"Escalation email sent for ticket {ticket_id}", {
                            "department": dept
                        })
                    else:
                        log_processing(request_id, f"Escalation email not sent for ticket {ticket_id}", {
                            "department": dept,
                            "error": "Email sending failed"
                        })
                except Exception as e:
                    # Log the error but continue processing
                    error_details = {
                        "error": str(e),
                        "traceback": traceback.format_exc(),
                        "ticket_id": ticket_id
                    }
                    log_processing(request_id, f"Error sending escalation email for ticket {ticket_id}", {
                        "error": str(e)
                    })
                    log_error(request_id, f"Error during escalation process: {str(e)}", error_details)
                    # Continue with ticket update despite escalation failure
                else:
                    log_processing(request_id, "Email service not configured; skipping escalation email", {
                        "ticket_id": ticket_id
                    })
            
            log_processing(request_id, f"Updated ticket {ticket_id}", updated_ticket)
            return updated_ticket
        else:
            log_error(request_id, f"Failed to update ticket: {ticket_id}", {})
            return {"error": "Failed to update ticket"}
    except Exception as e:
        error_details = {
            "error": str(e),
            "traceback": traceback.format_exc()
        }
        log_error(request_id, f"Error updating ticket: {str(e)}", error_details)
        raise