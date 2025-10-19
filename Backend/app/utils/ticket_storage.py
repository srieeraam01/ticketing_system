import json
import os
import datetime
from typing import Dict, List, Any, Optional, Union

# Path to the ticket storage file
TICKET_STORAGE_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), 
                                 "tickets", "local_storage_tickets.json")

def load_tickets() -> Dict[str, Any]:
    """Load tickets from the JSON storage file."""
    try:
        if os.path.exists(TICKET_STORAGE_PATH):
            with open(TICKET_STORAGE_PATH, 'r') as file:
                return json.load(file)
        else:
            # Return default structure if file doesn't exist
            return {
                "metadata": {
                    "last_updated": datetime.datetime.now().isoformat(),
                    "total_tickets": 0,
                    "status_counts": {
                        "pending": 0,
                        "in_progress": 0,
                        "escalated": 0,
                        "resolved": 0
                    }
                },
                "tickets": []
            }
    except Exception as e:
        print(f"Error loading tickets: {e}")
        # Return empty structure on error
        return {
            "metadata": {
                "last_updated": datetime.datetime.now().isoformat(),
                "total_tickets": 0,
                "status_counts": {
                    "pending": 0,
                    "in_progress": 0,
                    "escalated": 0,
                    "resolved": 0
                }
            },
            "tickets": []
        }

def save_tickets(data: Dict[str, Any]) -> bool:
    """Save tickets to the JSON storage file."""
    try:
        # Update metadata
        data["metadata"]["last_updated"] = datetime.datetime.now().replace(year=2023).isoformat()
        data["metadata"]["total_tickets"] = len(data["tickets"])
        
        # Update status counts
        status_counts = {
            "pending": 0,
            "in_progress": 0,
            "escalated": 0,
            "resolved": 0
        }
        
        for ticket in data["tickets"]:
            status = ticket.get("status", "pending").lower()
            if status in status_counts:
                status_counts[status] += 1
        
        data["metadata"]["status_counts"] = status_counts
        
        # Ensure directory exists
        os.makedirs(os.path.dirname(TICKET_STORAGE_PATH), exist_ok=True)
        
        # Write to file
        with open(TICKET_STORAGE_PATH, 'w') as file:
            json.dump(data, file, indent=2)
            file.flush()
            os.fsync(file.fileno())
        
        print(f"Ticket saved successfully to {TICKET_STORAGE_PATH}")
        return True
    except Exception as e:
        print(f"Error saving tickets: {e}")
        return False

def add_ticket(ticket_data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Add a new ticket to storage and return the saved ticket."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Initialize agent_interactions if not present
        if "agent_interactions" not in ticket_data:
            ticket_data["agent_interactions"] = []
        
        # Fix timestamps if they're in the future
        if "createdAt" in ticket_data:
            try:
                created_dt = datetime.datetime.fromisoformat(ticket_data["createdAt"])
                if created_dt.year > 2023:
                    ticket_data["createdAt"] = created_dt.replace(year=2023).isoformat()
            except:
                ticket_data["createdAt"] = datetime.datetime.now().replace(year=2023).isoformat()
                
        if "updatedAt" in ticket_data:
            try:
                updated_dt = datetime.datetime.fromisoformat(ticket_data["updatedAt"])
                if updated_dt.year > 2023:
                    ticket_data["updatedAt"] = updated_dt.replace(year=2023).isoformat()
            except:
                ticket_data["updatedAt"] = datetime.datetime.now().replace(year=2023).isoformat()
        
        # Add the new ticket
        data["tickets"].append(ticket_data)
        
        # Save updated data
        print(f"Saving ticket with ID: {ticket_data.get('id', 'unknown')}")
        if save_tickets(data):
            print(f"Successfully saved ticket with ID: {ticket_data.get('id', 'unknown')}")
            return ticket_data
        return None
    except Exception as e:
        print(f"Error adding ticket: {e}")
        return None

def update_ticket(ticket_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Update an existing ticket and return the updated ticket."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Find and update the ticket
        for ticket in data["tickets"]:
            if ticket.get("id") == ticket_id:
                # Update the ticket
                ticket.update(updates)
                
                # Save updated data
                if save_tickets(data):
                    return ticket
                return None
        
        return None  # Ticket not found
    except Exception as e:
        print(f"Error updating ticket: {e}")
        return None

def add_agent_interaction(ticket_id: str, agent_name: str, action: str, details: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Add an agent interaction to a ticket's history."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Find the ticket
        for ticket in data["tickets"]:
            if ticket.get("id") == ticket_id:
                # Initialize agent_interactions if not present
                if "agent_interactions" not in ticket:
                    ticket["agent_interactions"] = []
                
                # Create interaction record
                interaction = {
                    "timestamp": datetime.datetime.now().isoformat(),
                    "agent": agent_name,
                    "action": action,
                    "details": details
                }
                
                # Add to interactions
                ticket["agent_interactions"].append(interaction)
                
                # Update the updatedAt field
                ticket["updatedAt"] = datetime.datetime.now().isoformat()
                
                # Save updated data
                if save_tickets(data):
                    return ticket
                return None
        
        return None  # Ticket not found
    except Exception as e:
        print(f"Error adding agent interaction: {e}")
        return None

def get_agent_interactions(ticket_id: str) -> List[Dict[str, Any]]:
    """Get all agent interactions for a ticket."""
    try:
        ticket = get_ticket(ticket_id)
        if ticket:
            return ticket.get("agent_interactions", [])
        return []
    except Exception as e:
        print(f"Error getting agent interactions: {e}")
        return []

def get_ticket(ticket_id: str) -> Optional[Dict[str, Any]]:
    """Get a ticket by ID."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Find the ticket
        for ticket in data["tickets"]:
            if ticket.get("id") == ticket_id:
                return ticket
        
        return None  # Ticket not found
    except Exception as e:
        print(f"Error getting ticket: {e}")
        return None

def get_all_tickets() -> List[Dict[str, Any]]:
    """Get all tickets."""
    try:
        # Load existing tickets
        data = load_tickets()
        return data["tickets"]
    except Exception as e:
        print(f"Error getting all tickets: {e}")
        return []

def get_tickets_by_status(status: Union[str, List[str]]) -> List[Dict[str, Any]]:
    """Get tickets by status."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Convert single status to list
        if isinstance(status, str):
            status_list = [status.lower()]
        else:
            status_list = [s.lower() for s in status]
        
        # Filter tickets by status
        return [ticket for ticket in data["tickets"] if ticket.get("status", "").lower() in status_list]
    except Exception as e:
        print(f"Error getting tickets by status: {e}")
        return []

def get_tickets_by_department(department: Union[str, List[str]]) -> List[Dict[str, Any]]:
    """Get tickets by department."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Convert single department to list
        if isinstance(department, str):
            department_list = [department]
        else:
            department_list = department
        
        # Filter tickets by department
        return [ticket for ticket in data["tickets"] if ticket.get("department", "") in department_list]
    except Exception as e:
        print(f"Error getting tickets by department: {e}")
        return []

def get_tickets_needing_escalation() -> List[Dict[str, Any]]:
    """Get tickets that need escalation."""
    try:
        # Load existing tickets
        data = load_tickets()
        
        # Filter tickets that need escalation
        return [ticket for ticket in data["tickets"] if ticket.get("needs_escalation", False)]
    except Exception as e:
        print(f"Error getting tickets needing escalation: {e}")
        return []