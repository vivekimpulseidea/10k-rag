from dotenv import load_dotenv
load_dotenv()

from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings
from src.graph import build_graph

vs = Chroma(
    persist_directory="./chroma_db",
    embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"),
)

app = build_graph(vs)
result = app.invoke({"question": "How has the total liabilities changed?", "documents": [], "answer": "", "company": "Meta"},
config={"tags": ["10k"], "metadata": {"Company": "Meta"}, "run_name": "rag-query"},
)
print(result["answer"])