"""
Specialized Category Agents
Responsible for handling tickets in specific categories
"""
from crewai import Agent
from langchain_openai import ChatOpenAI

class HardwareAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        
    def create(self):
        return Agent(
            role="Hardware Support Specialist",
            goal="Resolve hardware-related support tickets efficiently",
            backstory="""You are an expert in hardware troubleshooting and repair.
            You can diagnose and provide solutions for hardware issues across various devices.""",
            verbose=True,
            llm=self.llm,
            allow_delegation=True
        )

class SoftwareAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        
    def create(self):
        return Agent(
            role="Software Support Specialist",
            goal="Resolve software-related support tickets efficiently",
            backstory="""You are an expert in software troubleshooting.
            You can diagnose and fix issues with applications, operating systems, and software configurations.""",
            verbose=True,
            llm=self.llm,
            allow_delegation=True
        )

class NetworkAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        
    def create(self):
        return Agent(
            role="Network Support Specialist",
            goal="Resolve network-related support tickets efficiently",
            backstory="""You are an expert in network troubleshooting and configuration.
            You can diagnose and fix connectivity issues, VPN problems, and network configurations.""",
            verbose=True,
            llm=self.llm,
            allow_delegation=True
        )

class AccessAgent:
    def __init__(self, llm=None):
        self.llm = llm or ChatOpenAI(model="gpt-4o-mini")
        
    def create(self):
        return Agent(
            role="Access Management Specialist",
            goal="Resolve access-related support tickets efficiently",
            backstory="""You are an expert in access management and permissions.
            You can handle account creation, permission changes, and access-related issues.""",
            verbose=True,
            llm=self.llm,
            allow_delegation=True
        )