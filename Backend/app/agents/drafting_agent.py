"""
Drafting Agent
Responsible for creating detailed responses to tickets
"""
from crewai import Agent
from langchain_openai import ChatOpenAI

class DraftingAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        
    def create(self):
        return Agent(
            role="Response Drafter",
            goal="Create detailed, accurate, and helpful responses to support tickets",
            backstory="""You are an expert technical writer specializing in IT support responses.
            You can craft clear, concise, and technically accurate responses to various IT issues.
            Your responses are professional, helpful, and tailored to the user's technical level.""",
            verbose=True,
            llm=self.llm,
            allow_delegation=False
        )