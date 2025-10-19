#!/usr/bin/env python3
import json
import os
import sys
import datetime
from pathlib import Path

# Add the parent directory to sys.path to import from app
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.utils.ticket_storage import TICKET_STORAGE_PATH

def clear_tickets():
    """Clear all tickets from the storage file and reset to empty state."""
    # Create empty ticket structure
    empty_data = {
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
    
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(TICKET_STORAGE_PATH), exist_ok=True)
        
        # Write empty structure to file
        with open(TICKET_STORAGE_PATH, 'w') as file:
            json.dump(empty_data, file, indent=2)
        
        print(f"Successfully cleared all tickets in {TICKET_STORAGE_PATH}")
        return True
    except Exception as e:
        print(f"Error clearing tickets: {e}")
        return False

if __name__ == "__main__":
    print("Clearing all tickets from storage...")
    success = clear_tickets()
    if success:
        print("All tickets have been cleared successfully.")
    else:
        print("Failed to clear tickets.")