"""
Utility for interacting with Pinecone vector database for knowledge retrieval.
This module provides functions to query the vector database for relevant information
based on ticket content and category.
"""

import os
import json
from typing import Dict, List, Any, Optional, Tuple
from pinecone import Pinecone
from dotenv import load_dotenv
from langchain_openai import OpenAIEmbeddings
import logging
from app.utils.escalation_logger import log_escalation_event

# Load environment variables
load_dotenv()

# Configure logging
logger = logging.getLogger("ticketing_system")

# Initialize Pinecone
PINECONE_API_KEY = os.getenv("PINECONE_API_KEY")
INDEX_NAME = os.getenv("INDEX_NAME") or "crew-ticketing-faq"

# Initialize OpenAI embeddings
embeddings = OpenAIEmbeddings(
    model="text-embedding-3-large",
    dimensions=1024,
    openai_api_key=os.getenv("OPENAI_API_KEY")
)

# Namespace mapping for different departments
DEPARTMENT_NAMESPACES = {
    "IT Support": "IAM",
    "Technical Support": "technical",
    "HR Department": "hr-policy",
    "HR": "hr-policy",
    "System Support": "system-request",
    "General": "other"
}

def initialize_pinecone():
    """Initialize Pinecone connection."""
    try:
        # Create Pinecone client instance
        pc = Pinecone(api_key=PINECONE_API_KEY)
        logger.info("Pinecone initialized successfully")
        
        # Check if index exists
        if INDEX_NAME not in [idx.name for idx in pc.list_indexes()]:
            logger.warning(f"Index {INDEX_NAME} does not exist in Pinecone")
            return False, None
        
        return True, pc
    except Exception as e:
        logger.error(f"Error initializing Pinecone: {str(e)}")
        return False, None

def get_knowledge_base_response(
    query: str, 
    namespace: str = "other", 
    top_k: int = 7
) -> Tuple[List[Dict[str, Any]], float]:
    """
    Query the vector database for relevant information based on the query and namespace.
    
    Args:
        query: The user's query text
        namespace: The namespace to query in Pinecone (default: "other")
        top_k: Number of results to return (default: 7)
        
    Returns:
        Tuple containing list of matching documents and the confidence score
    """
    try:
        # Initialize Pinecone if not already initialized
        if not hasattr(get_knowledge_base_response, "initialized") or not hasattr(get_knowledge_base_response, "pc"):
            get_knowledge_base_response.initialized, get_knowledge_base_response.pc = initialize_pinecone()
            
        if not get_knowledge_base_response.initialized:
            logger.error("Pinecone not initialized, cannot query vector database")
            return [], 0.0
        
        # Generate embedding for the query
        query_embedding = embeddings.embed_query(query)
        
        # Query Pinecone
        index = get_knowledge_base_response.pc.Index(INDEX_NAME)
        results = index.query(
            vector=query_embedding,
            top_k=top_k,
            namespace=namespace,
            include_metadata=True
        )
        
        # Process results
        matches = []
        max_score = 0.0
        
        for match in results.matches:
            if hasattr(match, 'metadata') and match.metadata:
                matches.append({
                    "text": match.metadata.get("text", ""),
                    "source": match.metadata.get("source", ""),
                    "score": match.score
                })
                max_score = max(max_score, match.score)
        
        # If no results in specific namespace, try the other namespace
        if not matches and namespace != "other":
            logger.info(f"No matches found in {namespace} namespace, trying other namespace")
            results = index.query(
                vector=query_embedding,
                top_k=top_k,
                namespace="other",
                include_metadata=True
            )
            
            for match in results.matches:
                if hasattr(match, 'metadata') and match.metadata:
                    matches.append({
                        "text": match.metadata.get("text", ""),
                        "source": match.metadata.get("source", ""),
                        "score": match.score
                    })
                    max_score = max(max_score, match.score)
        
        logger.info(f"Retrieved {len(matches)} matches from vector DB with max score {max_score}")
        return matches, max_score
    
    except Exception as e:
        logger.error(f"Error querying vector database: {str(e)}")
        return [], 0.0

def format_knowledge_response(matches: List[Dict[str, Any]]) -> str:
    """
    Format the knowledge base matches into a readable string.
    Combines retrieved texts into a single context.
    
    Args:
        matches: List of matching documents from the vector database
        
    Returns:
        Formatted string with combined knowledge base information for agent processing
    """
    if not matches:
        return "No relevant information found in the knowledge base."
    
    # Sort matches by score in descending order
    sorted_matches = sorted(matches, key=lambda x: x.get('score', 0), reverse=True)
    
    # Combine all retrieved texts into a single context
    combined_context = "COMBINED KNOWLEDGE BASE INFORMATION:\n\n"
    
    # First add a combined section with all content concatenated
    all_content = ""
    for match in sorted_matches:
        all_content += match.get('text', '') + "\n\n"
    
    combined_context += f"Complete Context:\n{all_content}\n\n"
    
    # Then include individual matches with their scores for reference
    combined_context += "Individual Matches:\n\n"
    for i, match in enumerate(sorted_matches, 1):
        combined_context += f"Match {i} (Score: {match.get('score', 0):.2f}):\n"
        combined_context += f"Source: {match.get('source', 'Unknown')}\n"
        combined_context += f"Content: {match.get('text', '')}\n\n"
    
    return combined_context

def should_escalate(matches: List[Dict[str, Any]], confidence_score: float, ticket_content: str = "", ticket_id: str = "unknown") -> bool:
    """
    Determine if a ticket should be escalated based on vector search results,
    critical keywords, or KB answers that indicate escalation.
    
    Args:
        matches: List of matching documents
        confidence_score: The confidence score from the vector search
        ticket_content: The content of the ticket to check for critical keywords
        ticket_id: The ID of the ticket for logging purposes
        
    Returns:
        Boolean indicating if the ticket should be escalated
    """
    logger.info(f"[ESCALATION] Evaluating escalation for ticket {ticket_id}")
    logger.info(f"[ESCALATION] Confidence score: {confidence_score}, Matches count: {len(matches)}")
    
    # Log the evaluation start
    log_escalation_event(ticket_id, "evaluation_start", {
        "confidence_score": confidence_score,
        "matches_count": len(matches),
        "ticket_content_preview": ticket_content[:100] if ticket_content else ""
    })
    
    # Check if the ticket contains critical keywords
    critical_issue = is_critical_issue(ticket_content)
    if critical_issue:
        logger.info(f"[ESCALATION] Ticket {ticket_id} contains critical keywords - recommending escalation")
        log_escalation_event(ticket_id, "decision", {
            "decision": "escalate",
            "reason": "critical_keywords",
            "keywords_detected": critical_issue_keywords(ticket_content)
        })
        return True
    
    # Check if any KB answer indicates escalation
    for match in matches:
        match_text = match.get('text', '').lower()
        match_score = match.get('score', 0)
        # Look for escalation indicators in KB answers
        escalation_indicators = [
            "escalate", "immediately mark", "escalate to", "notify manager",
            "mark ticket p1", "mark as p1", "escalation required"
        ]
        for indicator in escalation_indicators:
            if indicator in match_text:
                logger.info(f"[ESCALATION] KB answer for ticket {ticket_id} contains escalation indicator '{indicator}' - recommending escalation")
                logger.info(f"[ESCALATION] KB match score: {match_score}, KB text: {match_text[:100]}...")
                log_escalation_event(ticket_id, "decision", {
                    "decision": "escalate",
                    "reason": "kb_indicator",
                    "indicator": indicator,
                    "match_score": match_score,
                    "match_text_preview": match_text[:100]
                })
                return True
    
    # Only escalate if no matches found AND it's a critical issue
    if not matches and is_critical_issue(ticket_content):
        logger.info(f"[ESCALATION] No KB matches found for ticket {ticket_id} and contains critical keywords - recommending escalation")
        log_escalation_event(ticket_id, "decision", {
            "decision": "escalate",
            "reason": "no_kb_matches_and_critical",
            "keywords_detected": critical_issue_keywords(ticket_content)
        })
        return True
    
    # For general agent, don't escalate just because of low confidence
    # Only escalate for extremely low confidence scores (below 0.25)
    if confidence_score < 0.25:
        logger.info(f"[ESCALATION] Extremely low confidence score ({confidence_score}) for ticket {ticket_id} - recommending escalation")
        log_escalation_event(ticket_id, "decision", {
            "decision": "escalate",
            "reason": "extremely_low_confidence",
            "confidence_score": confidence_score
        })
        return True
    
    # Default to not recommending escalation
    logger.info(f"[ESCALATION] No escalation criteria met for ticket {ticket_id} - not recommending escalation")
    log_escalation_event(ticket_id, "decision", {
        "decision": "no_escalation",
        "reason": "no_criteria_met",
        "confidence_score": confidence_score,
        "matches_count": len(matches)
    })
    return False

def critical_issue_keywords(ticket_content: str = "") -> List[str]:
    """
    Helper function to identify which critical keywords are present in the ticket.
    
    Args:
        ticket_content: The content of the ticket to check for critical keywords
        
    Returns:
        List of critical keywords found in the ticket content
    """
    if not ticket_content:
        return []
        
    # Critical keywords to check for
    critical_keywords = ["urgent", "security breach", "system down", "critical", 
                         "emergency", "outage", "breach", "immediate", "p1"]
    
    # Convert to lowercase for case-insensitive matching
    content_lower = ticket_content.lower()
    
    # Return list of keywords found in the ticket content
    return [keyword for keyword in critical_keywords if keyword in content_lower]
    
def is_critical_issue(ticket_content: str = "") -> bool:
    """
    Helper function to determine if an issue is critical based on keywords.
    
    Args:
        ticket_content: The content of the ticket to check for critical keywords
        
    Returns:
        Boolean indicating if the issue is critical
    """
    if not ticket_content:
        return False
        
    # Check for critical keywords mentioned in the knowledge base
    critical_keywords = ["urgent", "security breach", "system down", "critical", 
                         "emergency", "outage", "breach", "immediate", "p1"]
    
    # Convert to lowercase for case-insensitive matching
    content_lower = ticket_content.lower()
    
    # Check if any critical keyword is in the ticket content
    for keyword in critical_keywords:
        if keyword in content_lower:
            return True
            
    return False

def extract_best_kb_answer(matches: List[Dict[str, Any]]) -> str:
    """
    Extract the best answer from knowledge base matches for agent processing.
    
    Args:
        matches: List of matching documents from the vector database
        
    Returns:
        The content of the best match for agent to rephrase
    """
    if not matches:
        return ""
    
    # Sort matches by score in descending order to get the best match
    sorted_matches = sorted(matches, key=lambda x: x.get('score', 0), reverse=True)
    best_match = sorted_matches[0]
    return best_match.get('text', '')