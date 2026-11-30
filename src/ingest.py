from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma

def build_index(chunks, persist_dir="./chroma_db"):
    return Chroma.from_documents(
        chunks,
        OpenAIEmbeddings(model="text-embedding-3-small"),
        persist_directory=persist_dir
    )
