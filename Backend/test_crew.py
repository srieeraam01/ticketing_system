import os
from dotenv import load_dotenv
from crew_config import process_ticket_request

# Load environment variables from .env file if it exists
load_dotenv()

def main():
    # Check if OpenAI API key is set
    if not os.getenv("OPENAI_API_KEY"):
        print("Warning: OPENAI_API_KEY environment variable is not set.")
        print("Please set your OpenAI API key to use this application.")
        print("You can set it by running: export OPENAI_API_KEY='your-api-key'")
        return
    
    print("=== CrewAI Ticketing System Test ===")
    print("Processing a sample ticket request...")
    
    # Test with a sample requirement
    sample_requirement = "Create a user authentication system with login, registration, and password reset functionality"
    
    try:
        result = process_ticket_request(sample_requirement)
        print("\n=== Result ===")
        print(result)
        print("\nCrewAI test completed successfully!")
    except Exception as e:
        print(f"\nError occurred: {e}")
        print("Please check your configuration and API key.")

if __name__ == "__main__":
    main()