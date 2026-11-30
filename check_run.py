from dotenv import load_dotenv
load_dotenv()

from src.parser import extract_text
from src.splitter import chunk
from src.ingest import build_index

filings = [
    ("data/GOOG-10-Q-Q3-2026.pdf", {"Company": "Google", "filing": "10-K", "Period": "Q3-2026"}),
    ("data/META-10-Q-Q3-2026.pdf", {"Company": "Meta", "filing": "10-K", "Period": "Q3-2026"}),
    ]

# docs = chunk(extract_text('data/META-10-Q-Q3-2026.pdf'), 1200, 150)
docs = []

for file, meta in filings:
    docs += chunk(extract_text(file), 1200, 150, {**meta, "source": file})

build_index(docs)
print('Indexed', len(docs), 'chunks')

from langchain_chroma import Chroma
from langchain_openai import OpenAIEmbeddings

vs = Chroma(embedding_function=OpenAIEmbeddings(model='text-embedding-3-small'), persist_directory="./chroma_db")

print('Chunks in index:', vs._collection.count())

