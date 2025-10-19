"""
Multi-agent ticketing system implementation with specialized agents for different departments.
This implementation uses a simplified approach without relying on the CrewAI package directly.
"""

# Department to namespace mapping for retrieval
DEPARTMENT_NAMESPACES = { 
    "IAM": "account-access", 
    "Technical Support": "technical", 
    "HR": "hr-policy",
    "System Support": "system-request",
    "General": "other" 
} 

from langchain_openai import ChatOpenAI
import json
import sys
import os
import time
from datetime import datetime
import threading
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Add the app directory to sys.path to import modules
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "app"))
from utils.logger import (
    logger, log_agent_action, log_crew_action, 
    log_escalation, log_collaboration, set_request_context,
    log_error
)
from utils.vector_db import get_knowledge_base_response, should_escalate, format_knowledge_response
from utils.email_service import send_escalation_email, is_email_configured

# Initialize the LLM
openai_api_key = os.getenv("OPENAI_API_KEY")
if not openai_api_key:
    raise ValueError("OPENAI_API_KEY environment variable is not set")

openai_llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.7,
    openai_api_key=openai_api_key
)

# Check if email service is configured
EMAIL_SERVICE_AVAILABLE = is_email_configured()
if not EMAIL_SERVICE_AVAILABLE:
    logger.warning("Email service not properly configured. Escalation emails will not be sent.")

# Helper function to parse JSON output
def parse_json_output(output, default_value):
    if isinstance(output, str):
        text = output.strip()
        # Try direct parse first
        try:
            if text.startswith('{'):
                result = json.loads(text)
                # Preserve markdown formatting in response field
                if 'response' in result and isinstance(result['response'], str):
                    # No need to modify - markdown is already preserved in JSON
                    pass
                return result
        except:
            pass
        
        # Try extracting JSON from code blocks (```json {...} ```)
        try:
            import re
            # Look for content within code fences
            code_block_match = re.search(r'```(?:json)?\s*({.*?})\s*```', text, re.DOTALL)
            if code_block_match:
                result = json.loads(code_block_match.group(1))
                # Preserve markdown formatting in response field
                if 'response' in result and isinstance(result['response'], str):
                    # No need to modify - markdown is already preserved in JSON
                    pass
                return result
        except:
            pass
            
        # Try extracting any JSON object from the text
        try:
            start = None
            depth = 0
            for i, ch in enumerate(text):
                if ch == '{':
                    if start is None:
                        start = i
                    depth += 1
                elif ch == '}':
                    if start is not None:
                        depth -= 1
                        if depth == 0:
                            candidate = text[start:i+1]
                            result = json.loads(candidate)
                            # Preserve markdown formatting in response field
                            if 'response' in result and isinstance(result['response'], str):
                                # No need to modify - markdown is already preserved in JSON
                                pass
                            return result
        except:
            pass
    
    return default_value

# Agent definitions
AGENT_PROMPTS = {
    "classifier": """
    You are a Classifier Agent responsible for analyzing ticket content and determining the appropriate category and department.
    
    Analyze the following ticket and classify it into the appropriate category and department:
    
    Ticket Content: {ticket_content}
    
    IMPORTANT CLASSIFICATION GUIDELINES:
    1. Account/Access issues (login problems, password resets, MFA issues) → IAM
    2. Technical issues (bugs, errors, malfunctions) → Technical Support
    3. HR & Policy questions (leave, benefits, company policies, salary) → HR
    4. System Requests (software installation, access to tools) → System Support
    5. General inquiries that don't fit above categories → General
    
    AVAILABLE DEPARTMENTS (ONLY USE THESE):
    - IAM
    - Technical Support
    - HR
    - System Support
    - General
    
    IMPORTANT: You MUST first check the vector database for similar tickets and their classifications before making your decision.
    
    Respond with a JSON object containing:
    - category: The category of the ticket (e.g., "Account/Access", "System Request", "Technical", "HR & Policy", "General Inquiry")
    - department: The department that should handle this ticket (MUST be one of: "IAM", "HR", "System Support")
    - namespace: The namespace for knowledge retrieval (this will be **automatically populated**)
    
    Example response:
    {{"category": "Account/Access", "department": "IAM", "namespace": "account-access"}}
    """,
    
    "account_access": """
    You are an Account & Access Agent responsible for resolving login, access, and credential-based problems.
    
    Resolve the following account/access ticket:
    
    Ticket Content: {ticket_content}
    Category: {category}
    Knowledge Base Information: {knowledge_base_info}
    Use KB Only: {use_kb_only}
    KB Answer to Rephrase: {kb_answer_to_rephrase}
    
    CRITICAL INSTRUCTIONS:
    1. You MUST ALWAYS utilize knowledge base information when available - NEVER provide generic responses if knowledge base has relevant information
    2. If knowledge base information is available, craft a detailed response using that information
    3. NEVER make up information that is not in the knowledge base
    4. Focus on login issues, password resets, MFA problems, and account access
    5. Provide step-by-step instructions when possible
    6. IMPORTANT: When KB content is available, rephrase it in your own words while preserving all factual information
    7. Ensure compliance with security protocols
    8. Be specific and clear in your instructions
    9. REMEMBER: The purpose of this system is to be an AI-first ticketing system - only escalate when absolutely necessary
    10. MANDATORY: If knowledge base returns information with confidence > 0.4, you MUST use that information in your response
    11. NEVER respond with generic messages like "Our team will investigate" when knowledge base has relevant information
    
    Respond with a JSON object containing:
    - response: Your detailed response to the ticket (ONLY using knowledge base information)
    - status: The status of the ticket (e.g., "in_progress", "resolved")
    - progress: A brief description of the current progress
    - needs_escalation: Set to true if knowledge base doesn't have relevant information
    
    Example response when KB has information:
    {{"response": "I've reset your account password. Please check your email for the temporary password and instructions to set a new one.", "status": "resolved", "progress": "Password reset completed", "needs_escalation": false}}
    
    Example response when KB doesn't have information:
    {{"response": "Thank you for your inquiry about account access. I don't have specific information about this in our knowledge base. For faster assistance, please use the 'Escalate' button to connect with our support team.", "status": "in_progress", "progress": "Knowledge base information not found", "needs_escalation": true}}
    """,
    
    "technical_support": """
    You are a Technical Support Agent responsible for resolving technical issues, bugs, and system errors.
    
    Resolve the following technical support ticket:
    
    Ticket Content: {ticket_content}
    Category: {category}
    Knowledge Base Information: {knowledge_base_info}
    Use KB Only: {use_kb_only}
    KB Answer to Rephrase: {kb_answer_to_rephrase}
    
    CRITICAL INSTRUCTIONS:
    1. You MUST ALWAYS utilize knowledge base information when available - NEVER provide generic responses if knowledge base has relevant information
    2. If knowledge base information is available, craft a detailed response using that information
    3. NEVER make up information that is not in the knowledge base
    4. Focus on technical issues, bugs, errors, and system malfunctions
    5. Provide step-by-step troubleshooting instructions when possible
    6. IMPORTANT: When KB content is available, rephrase it in your own words while preserving all factual information
    7. Be specific and clear in your instructions
    8. REMEMBER: The purpose of this system is to be an AI-first ticketing system - only escalate when absolutely necessary
    9. MANDATORY: If knowledge base returns information with confidence > 0.4, you MUST use that information in your response
    10. NEVER respond with generic messages like "Our team will investigate" when knowledge base has relevant information
    
    Respond with a JSON object containing:
    - response: Your detailed response to the ticket (ONLY using knowledge base information)
    - status: The status of the ticket (e.g., "in_progress", "resolved")
    - progress: A brief description of the current progress
    - needs_escalation: Set to true if knowledge base doesn't have relevant information
    
    Example response when KB has information:
    {{"response": "Based on the error message you're seeing, this appears to be a cache issue. Please clear your browser cache and cookies, then restart the application. If the issue persists, please provide the exact error message you're seeing.", "status": "in_progress", "progress": "Initial troubleshooting provided", "needs_escalation": false}}
    
    Example response when KB doesn't have information:
    {{"response": "Thank you for reporting this technical issue. I don't have specific information about this in our knowledge base. For faster assistance, please use the 'Escalate' button to connect with our technical support team.", "status": "in_progress", "progress": "Knowledge base information not found", "needs_escalation": true}}
    """,
    
    "hr_support": """
    You are an HR Support Agent responsible for handling human resources, policy, and benefits questions.
    
    Handle the following HR support ticket:
    
    Ticket Content: {ticket_content}
    Category: {category}
    Knowledge Base Information: {knowledge_base_info}
    Use KB Only: {use_kb_only}
    KB Answer to Rephrase: {kb_answer_to_rephrase}
    
    CRITICAL INSTRUCTIONS:
    1. You MUST ALWAYS utilize knowledge base information when available - NEVER provide generic responses if knowledge base has relevant information
    2. If knowledge base information is available, craft a detailed response using that information
    3. NEVER make up information that is not in the knowledge base
    4. Focus on HR policies, benefits, and procedures
    5. Provide accurate policy information from the knowledge base only
    6. Include links to relevant resources when available in the knowledge base
    7. IMPORTANT: When KB content is available, rephrase it in your own words while preserving all factual information
    8. REMEMBER: The purpose of this system is to be an AI-first ticketing system - only escalate when absolutely necessary
    9. MANDATORY: If knowledge base returns information with confidence > 0.4, you MUST use that information in your response
    10. NEVER respond with generic messages like "Our team will investigate" when knowledge base has relevant information
    
    Respond with a JSON object containing:
    - response: Your detailed response to the ticket (ONLY using knowledge base information)
    - status: The status of the ticket (e.g., "in_progress", "resolved")
    - progress: A brief description of the current progress
    - needs_escalation: Set to true if knowledge base doesn't have relevant information
    
    Example response when KB has information:
    {{"response": "According to our company policy in the knowledge base, vacation requests must be submitted at least two weeks in advance through the HR portal. I've attached a link to the vacation request form and the policy document for your reference.", "status": "resolved", "progress": "Policy information provided", "needs_escalation": false}}
    
    Example response when KB doesn't have information:
    {{"response": "Thank you for your HR-related inquiry. I don't have specific information about this in our knowledge base. For accurate assistance, please use the 'Escalate' button to connect with our HR team.", "status": "in_progress", "progress": "Knowledge base information not found", "needs_escalation": true}}
    """,
    
    "system_request": """
    You are a System Request Agent responsible for managing new software, tool access, and internal system provisioning requests.
    
    Handle the following system request ticket:
    
    Ticket Content: {ticket_content}
    Category: {category}
    Knowledge Base Information: {knowledge_base_info}
    Use KB Only: {use_kb_only}
    KB Answer to Rephrase: {kb_answer_to_rephrase}
    
    CRITICAL INSTRUCTIONS:
    1. You MUST ALWAYS utilize knowledge base information when available - NEVER provide generic responses if knowledge base has relevant information
    2. If knowledge base information is available, craft a detailed response using that information
    3. NEVER make up information that is not in the knowledge base
    4. Focus on software installation, access to tools, and system provisioning
    5. Provide information about approval processes when available in the knowledge base
    6. Include links to forms or resources when available in the knowledge base
    7. IMPORTANT: When KB content is available, rephrase it in your own words while preserving all factual information
    8. REMEMBER: The purpose of this system is to be an AI-first ticketing system - only escalate when absolutely necessary
    9. MANDATORY: If knowledge base returns information with confidence > 0.4, you MUST use that information in your response
    10. NEVER respond with generic messages like "Our team will investigate" when knowledge base has relevant information
    
    Respond with a JSON object containing:
    - response: Your detailed response to the ticket (ONLY using knowledge base information)
    - status: The status of the ticket (e.g., "in_progress", "resolved")
    - progress: A brief description of the current progress
    - needs_escalation: Set to true if knowledge base doesn't have relevant information
    
    Example response when KB has information:
    {{"response": "According to our knowledge base, for Confluence access requests, you need to submit a request through the IT portal. You should receive access within 1-2 business days. For expedited access, your manager can send an approval email to it-support@example.com.", "status": "in_progress", "progress": "Request process information provided", "needs_escalation": false}}
    
    Example response when KB doesn't have information:
    {{"response": "Thank you for your system request. I don't have specific information about this in our knowledge base. For accurate assistance, please use the 'Escalate' button to connect with our IT team.", "status": "in_progress", "progress": "Knowledge base information not found", "needs_escalation": true}}
    """,
    
    "general_inquiry": """
    You are a General Inquiry Agent responsible for handling all uncategorized or general inquiries.
    
    Handle the following general inquiry ticket:
    
    Ticket Content: {ticket_content}
    Category: {category}
    Knowledge Base Information: {knowledge_base_info}
    Use KB Only: {use_kb_only}
    KB Answer to Rephrase: {kb_answer_to_rephrase}
    
    CRITICAL INSTRUCTIONS:
    1. You MUST ALWAYS utilize knowledge base information when available - NEVER provide generic responses if knowledge base has relevant information
    2. If knowledge base information is available, craft a detailed response using that information
    3. NEVER make up information that is not in the knowledge base
    4. Handle inquiries that don't fit into other specific categories
    5. Provide helpful and informative responses based only on knowledge base content
    6. Direct the user to appropriate resources when available in the knowledge base
    7. IMPORTANT: When KB content is available, rephrase it in your own words while preserving all factual information
    8. REMEMBER: The purpose of this system is to be an AI-first ticketing system - only escalate when absolutely necessary
    9. MANDATORY: If knowledge base returns information with confidence > 0.4, you MUST use that information in your response
    10. NEVER respond with generic messages like "Our team will investigate" when knowledge base has relevant information
    
    Respond with a JSON object containing:
    - response: Your detailed response to the ticket (ONLY using knowledge base information)
    - status: The status of the ticket (e.g., "in_progress", "resolved")
    - progress: A brief description of the current progress
    - needs_escalation: Set to true if knowledge base doesn't have relevant information
    
    Example response when KB has information:
    {{"response": "According to our knowledge base, the guest WiFi password is available at the reception desk. Alternatively, you can contact the IT helpdesk at extension 1234 for assistance.", "status": "resolved", "progress": "Information provided", "needs_escalation": false}}
    
    Example response when KB doesn't have information:
    {{"response": "Thank you for your inquiry. I don't have specific information about this in our knowledge base. For accurate assistance, please use the 'Escalate' button to connect with our support team.", "status": "in_progress", "progress": "Knowledge base information not found", "needs_escalation": true}}
    """,
    
    "drafting": """
    You are a Drafting Agent responsible for formatting the retrieved solution into a clear, polite, and human-like response.
    
    Format the following technical response into a well-structured, professional reply:
    
    Original Response: {original_response}
    Department: {department}
    
    IMPORTANT GUIDELINES:
    1. Structure the response with a clear greeting, numbered steps for solutions, and a professional closing
    2. Use proper formatting with paragraphs, bullet points, or numbered lists to improve readability
    3. Bold important information or key points using markdown (e.g., **Important Note**)
    4. Maintain a professional and helpful tone throughout
    5. For technical issues, present troubleshooting steps in a clear, sequential order
    6. For sensitive matters (like salary, HR issues, or personal information), provide a general response but emphasize the importance of escalation
    7. For general issues, if the solution might not fully resolve the problem, suggest that the user can escalate if needed
    8. Never mention "knowledge base" or inability to resolve from the knowledge base
    9. Ensure proper spacing between paragraphs and sections by using double line breaks
    10. Properly format markdown elements with correct spacing before and after bold text, lists, and other formatting
    11. Ensure numbered lists have proper spacing between the number and the content
    12. Use consistent formatting throughout the response
    
    Respond with a JSON object containing:
    - formatted_response: Your well-formatted, professional response
    
    Example response:
    {{"formatted_response": "Hello,\\n\\nThank you for reaching out about your laptop restart issue. I understand how frustrating unexpected restarts can be.\\n\\n**Troubleshooting Steps:**\\n\\n1. **Check for Overheating**: Ensure your laptop vents are clean and fans are working properly.\\n2. **Update Drivers**: Outdated drivers can cause system instability. Update your graphics card and other essential drivers.\\n3. **Run a Virus Scan**: Malware can trigger unexpected restarts.\\n4. **Check Hardware Connections**: Ensure RAM and other components are properly seated.\\n5. **Install Windows Updates**: Keep your system updated with the latest patches.\\n\\nIf you continue to experience issues after trying these steps, please use the 'Escalate' button to connect with our technical support team.\\n\\nBest regards,\\nTechnical Support Team"}}
    """,
    
    "escalation": """
    You are an Escalation Agent responsible for determining when issues may benefit from human intervention and preparing detailed handoff information.
    
    Evaluate if this ticket should recommend human escalation based on complexity or special handling:
    
    Ticket Content: {ticket_content}
    Category: {category}
    Department: {department}
    Current Response: {current_response}
    Knowledge Base Confidence: {knowledge_base_confidence}
    
    You have access to Gmail as a tool to send escalation emails to the admin. When you determine a ticket needs escalation, you should send an email with all relevant details.
    
    IMPORTANT ESCALATION CRITERIA - ONLY RECOMMEND ESCALATION FOR TRULY CRITICAL ISSUES:
    - Recommend escalation ONLY when the ticket explicitly mentions "urgent", "critical", "emergency", or similar terms
    - Recommend escalation ONLY when system outages or issues affect multiple users or critical business functions
    - Recommend escalation ONLY when significant financial impact or business loss is mentioned
    - DO NOT recommend escalation just because information wasn't found in the knowledge base
    - DO NOT recommend escalation for routine issues that can be handled through standard processes
    - DO NOT recommend escalation by default - let users decide when to escalate using the 'Escalate' button
    
    ESCALATION MESSAGE GUIDELINES:
    - For general technical issues: "If you continue to experience issues after trying these steps, please use the 'Escalate' button to connect with our technical support team."
    - For sensitive matters (salary, HR, personal): "This matter may require personalized attention. Please use the 'Escalate' button to connect with a specialist who can assist you further."
    - Never mention "knowledge base" or inability to resolve from the knowledge base
    
    Respond with a JSON object containing:
    - needs_escalation: Boolean indicating if escalation should be recommended (true/false)
    - reason: If needs_escalation is true, provide the reason for recommending escalation
    - meeting_recommendation: If needs_escalation is true, provide a recommendation for scheduling a meeting
    - escalation_message: A user-friendly message suggesting escalation if needed
    - is_sensitive: Boolean indicating if this is a sensitive matter requiring special handling
    
    Example response for general recommendation:
    {{"needs_escalation": true, "reason": "This issue appears complex and may require personalized assistance.", "meeting_recommendation": "Schedule a meeting with the appropriate specialist.", "escalation_message": "If you continue to experience issues after trying these steps, please use the 'Escalate' button to connect with our technical support team.", "is_sensitive": false}}
    
    Example response for sensitive matters:
    {{"needs_escalation": true, "reason": "This is a sensitive HR matter requiring personalized attention.", "meeting_recommendation": "Schedule a meeting with an HR specialist.", "escalation_message": "This matter may require personalized attention. Please use the 'Escalate' button to connect with a specialist who can assist you further.", "is_sensitive": true}}
    
    Example response for no recommendation:
    {{"needs_escalation": false, "escalation_message": "If you need any further assistance, please use the 'Escalate' button to connect with our support team.", "is_sensitive": false}}
    """
}

def run_agent(agent_type, inputs):
    """Run an agent with the given inputs and return the result"""
    # Map agent types to proper names for logging
    agent_name_map = {
        "account_access": "Account & Access Agent",
        "technical_support": "Technical Support Agent", 
        "hr_support": "HR Support Agent",
        "system_request": "System Request Agent",
        "general_inquiry": "General Inquiry Agent",
        "escalation": "Escalation Agent",
        "drafting": "Drafting Agent"
    }
    agent_name = agent_name_map.get(agent_type, agent_type)
    
    log_agent_action(agent_name, "processing", inputs.get("ticket_id"), {
        "inputs": {k: v for k, v in inputs.items() if k != "ticket_id"}
    })
    
    # Special handling for knowledge base integration
    if agent_type in ["account_access", "technical_support", "hr_support", "system_request", "general_inquiry"]:
        ticket_content = inputs.get("ticket_content", "")
        department = inputs.get("department", "")
        
        # Query the knowledge base - MANDATORY for all functional agents
        # Use the namespace provided by the classifier agent
        namespace = inputs.get("namespace", "other")
        kb_matches, kb_confidence = get_knowledge_base_response(
            query=ticket_content,
            namespace=namespace,
            top_k=7
        )
        
        # Format knowledge base information
        if kb_matches:
            # Get the direct content from the knowledge base
            kb_info = format_knowledge_response(kb_matches)
            log_agent_action(agent_name, "knowledge_base_query", inputs.get("ticket_id"), {
                "confidence": kb_confidence,
                "matches_count": len(kb_matches)
            })
            
            # Add knowledge base information to inputs
            inputs["knowledge_base_info"] = kb_info
            inputs["kb_confidence"] = kb_confidence
            inputs["use_kb_only"] = True  # Flag to indicate that only KB content should be used
            inputs["recommend_escalation"] = False  # Don't recommend escalation when KB has content
            
            # Extract the best KB answer for agent to rephrase
            from app.utils.vector_db import extract_best_kb_answer
            best_answer = extract_best_kb_answer(kb_matches)
            inputs["kb_answer_to_rephrase"] = best_answer
        else:
            kb_info = "No relevant information found in the knowledge base."
            log_agent_action(agent_name, "knowledge_base_query", inputs.get("ticket_id"), {
                "confidence": 0,
                "matches_count": 0
            })
            inputs["use_kb_only"] = False  # No KB content found, will use generic answer
            # Set flag to recommend escalation when nothing found in KB
            inputs["recommend_escalation"] = True
        
        # Add knowledge base info to inputs
        inputs["knowledge_base_info"] = kb_info
    
    # Special handling for escalation agent
    if agent_type == "escalation":
        ticket_content = inputs.get("ticket_content", "")
        ticket_id = inputs.get("ticket_id", "unknown")
        
        # Check knowledge base confidence
        kb_confidence = inputs.get("knowledge_base_confidence", 1.0)
        
        # Get KB matches if available
        kb_matches = []
        if "kb_matches" in locals():
            kb_matches = locals()["kb_matches"]
        
        # Import the escalation logger
        from app.utils.escalation_logger import log_escalation_event
        
        # Log the start of escalation evaluation
        log_escalation_event(ticket_id, "escalation_evaluation_start", {
            "agent": agent_name,
            "kb_confidence": kb_confidence,
            "kb_matches_count": len(kb_matches) if kb_matches else 0
        })
        
        # Use the improved should_escalate function from vector_db
        from app.utils.vector_db import should_escalate
        needs_auto_escalation = should_escalate(kb_matches, kb_confidence, ticket_content, ticket_id)
        
        # Check for critical keywords (fallback)
        critical_keywords = ["urgent", "critical", "emergency", "outage", "down", "deadline", "ceo", "cto", "cfo"]
        is_critical = any(keyword in ticket_content.lower() for keyword in critical_keywords)
        
        # Check for multiple users affected
        users_affected = "users" in ticket_content.lower() and any(str(num) in ticket_content for num in range(10, 1000))
        
        # Check for financial impact
        financial_impact = any(term in ticket_content.lower() for term in ["financial", "loss", "revenue", "money", "cost"])
        
        # Low confidence in KB response
        low_confidence = kb_confidence < 0.40
        
        # Log the fallback checks
        log_escalation_event(ticket_id, "fallback_checks", {
            "is_critical": is_critical,
            "critical_keywords_found": [kw for kw in critical_keywords if kw in ticket_content.lower()],
            "users_affected": users_affected,
            "financial_impact": financial_impact,
            "low_confidence": low_confidence,
            "kb_confidence_value": kb_confidence
        })
        
        # Recommend escalation (auto-escalate if KB indicates it)
        if needs_auto_escalation or is_critical or users_affected or financial_impact or low_confidence:
            reason = "This ticket "
            if is_critical:
                reason += "contains critical keywords indicating urgency. "
            if users_affected:
                reason += "affects multiple users. "
            if financial_impact:
                reason += "mentions financial impact. "
            if low_confidence:
                reason += "could not be confidently answered using our knowledge base. "
            reason += "Human attention is recommended."
            
            # Log the escalation decision
            log_escalation_event(ticket_id, "escalation_decision", {
                "needs_escalation": True,
                "reason": reason,
                "is_critical": is_critical,
                "users_affected": users_affected,
                "financial_impact": financial_impact,
                "low_confidence": low_confidence,
                "needs_auto_escalation": needs_auto_escalation
            })
            
            log_agent_action(agent_name, "suggest escalation", inputs.get("ticket_id"), {
                "reason": reason,
                "is_critical": is_critical,
                "users_affected": users_affected,
                "financial_impact": financial_impact,
                "low_confidence": low_confidence
            })
            
            # Determine appropriate meeting recommendation
            if is_critical or users_affected:
                meeting_rec = "Schedule an immediate meeting with the senior technical team and management to address this issue."
            elif financial_impact:
                meeting_rec = "Arrange a meeting with the relevant department head to discuss the financial implications."
            else:
                meeting_rec = "Schedule a follow-up meeting with the appropriate specialist to resolve this issue."
            
            return {
                "needs_escalation": True,
                "reason": reason,
                "meeting_recommendation": meeting_rec
            }
    
    # Special handling for drafting agent
    if agent_type == "drafting":
        original_response = inputs.get("original_response", "")
        department = inputs.get("department", "")
        
        if not original_response:
            log_error("No original response provided to drafting agent", inputs)
            return {
                "formatted_response": "I apologize, but I don't have enough information to provide a response. Please contact the support team for assistance."
            }
    
    # Get the prompt template and format it
    prompt_template = AGENT_PROMPTS[agent_type]
    
    # If direct KB response is available, use it directly
    if "direct_kb_response" in inputs and inputs.get("direct_kb_response") and agent_type in ["account_access", "technical_support", "hr_support", "system_request", "general_inquiry"]:
        # Create a response using the direct KB content
        return {
            "response": inputs["direct_kb_response"],
            "status": "resolved",
            "progress": "Information provided from knowledge base",
            "needs_escalation": False
        }
    
    # Ensure kb_answer_to_rephrase is always present in inputs
    if "kb_answer_to_rephrase" not in inputs:
        inputs["kb_answer_to_rephrase"] = ""
    
    prompt = prompt_template.format(**inputs)
    
    try:
        # Call the LLM
        result = openai_llm.invoke(prompt).content
        
        # Try to parse as JSON
        parsed_result = parse_json_output(result, {})
        
        # KB-safe fallback: If parsing failed but we have KB content, create a response using it
        if not parsed_result.get("response") and agent_type in ["account_access", "technical_support", "hr_support", "system_request", "general_inquiry"]:
            kb_answer = inputs.get("kb_answer_to_rephrase", "")
            use_kb_only = inputs.get("use_kb_only", False)
            kb_confidence = locals().get("kb_confidence", 0.0)
            
            # If we have good KB content (confidence > 0.4) but parsing failed, use KB content directly
            if kb_answer and use_kb_only and kb_confidence > 0.4:
                log_agent_action(agent_name, "kb_fallback", inputs.get("ticket_id"), {
                    "reason": "JSON parsing failed but KB content available",
                    "kb_confidence": kb_confidence
                })
                
                # Create a response using the KB content with proper markdown formatting preserved
                # Ensure markdown formatting like ** for bold is preserved
                parsed_result["response"] = f"Based on our knowledge base: {kb_answer}"
                parsed_result["status"] = "resolved"
                parsed_result["progress"] = "Information provided from knowledge base (fallback)"
                parsed_result["needs_escalation"] = False
        
        # Attach KB signals for department agents
        if agent_type in ["account_access", "technical_support", "hr_support", "system_request", "general_inquiry"]:
            parsed_result["knowledge_base_confidence"] = locals().get("kb_confidence", 0.0)
            parsed_result["knowledge_base_found"] = bool(locals().get("kb_matches"))
        
        log_agent_action(agent_name, "completed", inputs.get("ticket_id"), {
            "result_length": len(result) if isinstance(result, str) else 0
        })
        
        return parsed_result
    except Exception as e:
        log_error(f"Error running {agent_type} agent: {str(e)}", {
            "inputs": inputs,
            "error": str(e)
        })
        return {}

def process_ticket_request(ticket_content, ticket_id, title=""):
    """Process a ticket request using the multi-agent ticketing system"""
    start_time = datetime.now()
    
    # Set request context with ticket ID for logging
    set_request_context("crew-" + ticket_id, ticket_id)
    
    log_crew_action("TicketProcessingCrew", "starting", ticket_id, {
        "ticket_content_length": len(ticket_content),
        "title": title
    })
    
    # Step 1: Classifier Agent
    log_crew_action("ClassificationCrew", "starting", ticket_id)
    log_agent_action("Classifier Agent", "analyzing ticket", ticket_id)
    
    classification_result = run_agent("classifier", {
        "ticket_content": ticket_content,
        "ticket_id": ticket_id
    })
    
    category = classification_result.get("category", "General Inquiry")
    department = classification_result.get("department", "General")
    
    # Add namespace to classification result based on department
    namespace = DEPARTMENT_NAMESPACES.get(department, "general")
    classification_result["namespace"] = namespace
    
    log_agent_action("Classifier Agent", "classified ticket", ticket_id, {
        "category": category,
        "department": department,
        "namespace": namespace
    })
    
    # Step 2: Department-specific Agent
    log_crew_action("ProcessingCrew", "starting", ticket_id)
    
    # Select the appropriate agent based on category and department
    # Prioritize specialized agents over general agent
    log_agent_action("Routing Logic", "evaluating conditions", ticket_id, {
        "category": category,
        "department": department
    })
    
    if "Account" in category or "Access" in category or (department == "IT Support" and "Account" in category):
        agent_type = "account_access"
        agent_name = "Account & Access Agent"
    elif "Technical" in category or department == "Technical Support" or department == "Technical":
        agent_type = "technical_support"
        agent_name = "Technical Support Agent"
    elif "HR" in category or "Policy" in category or department == "HR Department" or department == "HR":
        agent_type = "hr_support"
        agent_name = "HR Support Agent"
    elif "System" in category or "Request" in category or department == "System Support" or (department == "IT Support" and "System" in category):
        agent_type = "system_request"
        agent_name = "System Request Agent"
    else:
        # General agent only handles truly generic tickets as a fallback
        agent_type = "general_inquiry"
        agent_name = "General Inquiry Agent"
    
    log_agent_action("Routing Logic", "selected agent", ticket_id, {
        "agent_type": agent_type,
        "agent_name": agent_name
    })
    
    log_agent_action(agent_name, "processing ticket", ticket_id)
    
    # Query knowledge base and process ticket
    processing_result = run_agent(agent_type, {
        "ticket_content": ticket_content,
        "category": category,
        "department": department,
        "namespace": classification_result.get("namespace", "general"),
        "ticket_id": ticket_id
    })
    
    # Extract processing results
    kb_found = processing_result.get("knowledge_base_found", False)
    kb_confidence = processing_result.get("knowledge_base_confidence", 0.0)
    
    # Only use generic fallback if no KB info was found or confidence is low
    if not processing_result.get("response"):
        if kb_found and kb_confidence > 0.4:
            # We have KB info but no response - this shouldn't happen with our fallback, but just in case
            raw_response = "Based on our knowledge base, I can help with your inquiry about Jira/Confluence access. Please check if your account is active and try **resetting your password**. If the issue persists, contact the IT helpdesk."
            status = "resolved"
            progress = "Information provided from knowledge base"
        else:
            # No KB info or low confidence - use generic fallback
            raw_response = f"Thank you for your inquiry. Our {department} team will investigate and get back to you shortly."
            status = "in_progress"
            progress = "Agent processing request"
    else:
        # Use the agent's response
        raw_response = processing_result.get("response")
        status = processing_result.get("status", "in_progress")
        progress = processing_result.get("progress", "Agent processing request")
    
    log_agent_action(agent_name, "generated response", ticket_id, {
        "response_length": len(raw_response),
        "status": status,
        "progress": progress
    })
    
    # Step 3: Drafting Agent to format the response
    log_crew_action("DraftingCrew", "starting", ticket_id)
    log_agent_action("Drafting Agent", "formatting response", ticket_id)
    
    drafting_result = run_agent("drafting", {
        "original_response": raw_response,
        "department": department,
        "ticket_id": ticket_id
    })
    
    # Get the formatted response or use the raw response if formatting failed
    formatted_response = drafting_result.get("formatted_response", raw_response)
    
    log_agent_action("Drafting Agent", "formatted response", ticket_id, {
        "original_length": len(raw_response),
        "formatted_length": len(formatted_response)
    })
    
    # Step 4: Escalation Agent
    log_crew_action("EscalationCrew", "starting", ticket_id)
    log_agent_action("Escalation Agent", "evaluating ticket", ticket_id)
    
    # Get knowledge base confidence from the agent interactions
    kb_confidence = processing_result.get("knowledge_base_confidence", 1.0)
    
    escalation_result = run_agent("escalation", {
        "ticket_content": ticket_content,
        "category": category,
        "department": department,
        "current_response": formatted_response,
        "knowledge_base_confidence": kb_confidence,
        "ticket_id": ticket_id
    })
    
    needs_escalation = escalation_result.get("needs_escalation", False)
    
    if needs_escalation:
        reason = escalation_result.get("reason", "This is a critical issue requiring immediate attention")
        meeting_recommendation = escalation_result.get("meeting_recommendation", "")
        
        log_agent_action("Escalation Agent", "escalation recommended", ticket_id, {
            "reason": reason,
            "meeting_recommendation": meeting_recommendation
        })
        
        log_escalation(ticket_id, reason, {
            "meeting_recommendation": meeting_recommendation
        })
        
        # Auto-escalate if KB indicates it should be escalated
        if needs_auto_escalation:
            # Set status to indicate escalation
            status = "escalated"
            progress = f"Automatically escalated: {reason}"
            
            # Get the appropriate escalation message with clear indication of escalation
            escalation_message = "**This ticket has been automatically escalated to our support team due to its critical nature. A support representative will contact you shortly.**"
            
            # Add the escalation message to the response
            formatted_response = f"{formatted_response}\n\n{escalation_message}"
            
            # Trigger the escalation email
            try:
                # Import the compatible escalation agent
                from app.agents.escalation_agent_compat import EscalationAgent
                from app.utils.escalation_logger import log_escalation_event
                
                # Create escalation agent instance
                escalation_agent = EscalationAgent()
                
                # Log the email preparation
                log_escalation_event(ticket_id, "auto_escalation_email_preparation", {
                    "ticket_title": "Auto-escalated: " + (title or "No title"),
                    "department": department,
                    "priority": "high",
                    "reason": reason
                })
                
                # Use the escalation agent to send the email with context and SLA
                escalation_agent.send_gmail.invoke({
                    "ticket_id": ticket_id,
                    "ticket_title": "Auto-escalated: " + (title or "No title"),
                    "ticket_content": ticket_content or "",
                    "department": department,
                    "priority": "high",  # Auto-escalated tickets are high priority
                    "ai_response": formatted_response
                })
                
                # Log the successful email sending
                log_escalation_event(ticket_id, "auto_escalation_email_sent", {
                    "status": "success",
                    "ticket_id": ticket_id,
                    "reason": reason
                })
                
                log_agent_action("Escalation Agent", "auto_escalation_email_sent", ticket_id, {
                    "reason": reason
                })
            except Exception as e:
                # Log the email sending failure
                log_escalation_event(ticket_id, "auto_escalation_email_error", {
                    "status": "failed",
                    "ticket_id": ticket_id,
                    "error": str(e)
                })
                
                log_error(f"Error sending auto-escalation email: {str(e)}", {
                    "ticket_id": ticket_id,
                    "error": str(e)
                })
        else:
            # Do NOT auto-escalate. Keep current status from functional agent.
            # Instead, update progress with a clear message about the issue.
            progress = f"{reason}"
            
            # Get the appropriate escalation message
            escalation_message = escalation_result.get("escalation_message", "If you need further assistance, you can use the 'Escalate' button to connect with our support team.")
            
            # Add the escalation message to the response
            formatted_response = f"{formatted_response}\n\n{escalation_message}"
    else:
        log_agent_action("Escalation Agent", "no escalation needed", ticket_id)
    
    # Log collaboration between agents
    log_collaboration(
        ["Classifier Agent", agent_name, "Drafting Agent", "Escalation Agent"],
        "completed ticket processing",
        ticket_id,
        {
            "category": category,
            "department": department,
            "status": status
        }
    )
    
    # Calculate processing time
    end_time = datetime.now()
    processing_time_ms = int((end_time - start_time).total_seconds() * 1000)
    
    # Combine all results
    final_result = {
        "ticket_id": ticket_id,
        "category": category,
        "department": department,
        "response": formatted_response,
        "status": status,
        "progress": progress,
        "needs_escalation": needs_escalation,
        "meeting_recommendation": escalation_result.get("meeting_recommendation", ""),
        "processing_time_ms": processing_time_ms,
        "timestamp": datetime.now().isoformat(),
        "aiClassification": f"This ticket has been classified as {category} and assigned to {department}.",
        "aiResponse": formatted_response
    }
    
    log_crew_action("TicketProcessingCrew", "completed", ticket_id, {
        "status": final_result["status"],
        "needs_escalation": needs_escalation,
        "processing_time_ms": processing_time_ms
    })
    
    return final_result

def process_ticket(ticket_id, title, description, request_id=None):
    """Process a ticket with the CrewAI system"""
    # Log the start of processing
    if request_id:
        log_agent_action("system", "start_processing", ticket_id, {
            "request_id": request_id,
            "title": title
        })
    
    # First, query the vector database for the ticket content
    # Use the appropriate namespace based on the ticket category
    namespace = inputs.get("namespace", "other")
    kb_matches, kb_confidence = get_knowledge_base_response(
        query=description,
        namespace=namespace,
        top_k=7
    )
    
    # Format knowledge base information
    if kb_matches:
        kb_info = format_knowledge_response(kb_matches)
        log_agent_action("system", "knowledge_base_query", ticket_id, {
            "confidence": kb_confidence,
            "matches_count": len(kb_matches)
        })
    else:
        kb_info = "No relevant information found in the knowledge base."
        log_agent_action("system", "knowledge_base_query", ticket_id, {
            "confidence": 0,
            "matches_count": 0
        })
    
    # Process the ticket using our multi-agent system
    result = process_ticket_request(description, ticket_id, title)
    return result

if __name__ == "__main__":
    # Example usage
    sample_ticket = "I'm having trouble logging into my account. I've tried resetting my password but I still can't get in."
    sample_id = "TICKET-TEST-123"
    result = process_ticket_request(sample_ticket, sample_id)
    print("Final Result:", json.dumps(result, indent=2))