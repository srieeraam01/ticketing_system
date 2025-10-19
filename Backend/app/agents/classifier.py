"""
Ticket Classifier Agent
Responsible for initial ticket classification into appropriate categories
"""
from crewai import Agent
from langchain_openai import ChatOpenAI

class ClassifierAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        
    def create(self):
        return Agent(
            role="Ticket Classifier",
            goal="Accurately classify incoming support tickets into appropriate categories",
            backstory="""You are an expert ticket classifier for an IT support system.
            Your job is to analyze incoming tickets and determine which category they belong to.
            You have extensive knowledge of IT systems and common issues.""",
            verbose=True,
            llm=self.llm,
            tools=[],  # Will be added later
            allow_delegation=False
        )