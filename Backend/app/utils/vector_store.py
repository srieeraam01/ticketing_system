import os 
from langchain_openai import OpenAIEmbeddings 
from langchain.vectorstores import Pinecone 
from pinecone import Pinecone as PC 
from dotenv import load_dotenv 
 
load_dotenv() 
 
def retrieve_answer(query: str, namespace="general"): 
    api_key = os.getenv("PINECONE_API_KEY") 
    pc = PC(api_key=api_key) 
    index = pc.Index(os.getenv("INDEX_NAME", "crew-ticketing-faq")) 
    embeddings = OpenAIEmbeddings() 
    vectorstore = Pinecone(index, embeddings.embed_query, "text", namespace=namespace) 
    docs = vectorstore.similarity_search(query, k=2) 
    if not docs: 
        return None 
    return "\n\n".join([d.page_content for d in docs])