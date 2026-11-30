from typing import TypedDict
from langgraph.graph import StateGraph, END
from langchain_openai import ChatOpenAI, OpenAIEmbeddings
from langchain_chroma import Chroma


class State(TypedDict):
    question: str
    documents: list
    answer: str

def retrieve(state: State, vectorstore: Chroma) -> dict:
    docs = vectorstore.similarity_search(state["question"], k=5, filter={"Company": "Meta"})
    return {"documents": docs}

def generate(state: State) -> dict:
    llm = ChatOpenAI(model="gpt-4o-mini")
    context = "\n\n".join(f"[{d.metadata.get('Company')} {d.metadata.get('filing')} {d.metadata.get('Period')}] {d.page_content}" for d in state["documents"])
    prompt = (
        "Answer using ONLY the context below. Cite the item/section. "
        "If the answer is not in the context, say so.\n\n"
        f"Context:\n{context}\n\nQuestion: {state['question']}"
    )
    return {"answer": llm.invoke(prompt).content}

def build_graph(vectorstore: Chroma):
    graph = StateGraph(State)
    graph.add_node("retrieve", lambda s: retrieve(s, vectorstore))
    graph.add_node("generate", generate)
    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()