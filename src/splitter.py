from langchain_text_splitters import RecursiveCharacterTextSplitter

def chunk(text: str, size: int, overlap: int, metadata: dict | None = None):
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        separators=["\n\nItem ", "\n\n", "\n", ".", ""],
    )
    return splitter.create_documents([text], metadatas=[metadata or {}])
