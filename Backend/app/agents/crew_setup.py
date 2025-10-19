from crewai import Agent 
from app.utils.vector_store import retrieve_answer 
from app.utils.email_service import send_escalation_email 
 
# --- CLASSIFIER AGENT --- 
classifier = Agent( 
    role="Ticket Classifier", 
    goal="Categorize each ticket into one of the following: Technical, Account/Access, HR & Policy, System Request, Other.", 
    backstory="An AI helpdesk assistant trained to triage internal support tickets using vector database for accurate classification." 
) 
 
# --- CATEGORY AGENTS --- 
tech_agent = Agent( 
    role="Technical Support Agent", 
    goal="Provide solutions to technical or system malfunction queries.", 
    backstory="An experienced IT support assistant with strong technical troubleshooting skills." 
) 
 
account_agent = Agent( 
    role="Account and Access Specialist", 
    goal="Resolve login, access, and credential-related issues.", 
    backstory="Handles all account, password, and permission issues." 
) 
 
hr_agent = Agent( 
    role="HR & Policy Assistant", 
    goal="Provide responses related to HR procedures, policy clarifications, and compliance matters.", 
    backstory="A digital HR representative familiar with company rules and guidelines." 
) 
 
system_agent = Agent( 
    role="System Request Manager", 
    goal="Assist with new system requests, software installations, or tool access requests.", 
    backstory="Manages provisioning and access for internal tools." 
) 
 
# --- ESCALATION AGENT --- 
escalation_agent = Agent( 
    role="Escalation Officer", 
    goal="If other agents cannot resolve an issue, draft an escalation note and email it to the IT Manager.", 
    backstory="Ensures that no ticket remains unresolved." 
) 
 
# --- DRAFTING AGENT --- 
drafting_agent = Agent( 
    role="Response Drafter", 
    goal="Summarize and format the final response in a clear, polite tone for internal communication.", 
    backstory="Makes sure final messages are professional, helpful, and human-like." 
) 
 
# --- MAIN LOGIC --- 
def handle_ticket(query: str): 
    # Use classifier with vector database knowledge
    category = classifier.think(f"Using vector database knowledge, classify this ticket: {query}") 
 
    # Retrieve answers from vector database based on category
    if "tech" in category.lower(): 
        solution = retrieve_answer(query, namespace="technical") 
    elif "account" in category.lower() or "access" in category.lower(): 
        solution = retrieve_answer(query, namespace="account_access") 
    elif "hr" in category.lower() or "policy" in category.lower(): 
        solution = retrieve_answer(query, namespace="hr_policy") 
    elif "system" in category.lower(): 
        solution = retrieve_answer(query, namespace="system_request") 
    else: 
        solution = retrieve_answer(query, namespace="other") 
 
    if not solution or len(solution.strip()) < 20: 
        send_escalation_email( 
            subject=f"[Escalation Required] Ticket: {query[:40]}...", 
            message=f"The following ticket could not be resolved automatically:\n\n{query}\n\nPlease review." 
        ) 
        return "This issue has been escalated to the IT team for further review." 
 
    final_response = drafting_agent.think(f"Draft a professional internal response for: {solution}") 
    return f"Category: {category}\n\n{final_response}"