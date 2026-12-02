from typing import NotRequired, TypedDict

from langchain_chroma import Chroma
from langchain_core.language_models import BaseChatModel
from langgraph.graph import END, StateGraph

from src.config import get_settings


class State(TypedDict):
    question: str
    documents: list
    answer: str
    company: NotRequired[str | None]


def retrieve(state: State, vectorstore: Chroma, company: str | None = None, k: int | None = None) -> dict:
    """Top-k similarity search, optionally restricted to one company's chunks.

    `company` defaults to `state["company"]`; when neither is set, all companies are searched.
    """
    company = company or state.get("company")
    k = k or get_settings().retrieval_k
    search_filter = {"Company": company} if company else None
    docs = vectorstore.similarity_search(state["question"], k=k, filter=search_filter)
    return {"documents": docs}


def default_llm() -> BaseChatModel:
    from langchain_openai import ChatOpenAI

    s = get_settings()
    return ChatOpenAI(model=s.chat_model, api_key=s.openai_api_key)


def generate(state: State, llm: BaseChatModel) -> dict:
    if not state["documents"]:
        return {"answer": "No matching filing content was found for this question."}
    context = "\n\n".join(
        f"[{d.metadata.get('Company')} {d.metadata.get('filing')} {d.metadata.get('Period')}] {d.page_content}"
        for d in state["documents"]
    )
    prompt = (
        "Answer using ONLY the context below. Cite the item/section. "
        "If the answer is not in the context, say so.\n\n"
        f"Context:\n{context}\n\nQuestion: {state['question']}"
    )
    return {"answer": llm.invoke(prompt).content}


def build_graph(vectorstore: Chroma, llm: BaseChatModel | None = None):
    llm = llm or default_llm()
    graph = StateGraph(State)
    graph.add_node("retrieve", lambda s: retrieve(s, vectorstore))
    graph.add_node("generate", lambda s: generate(s, llm))
    graph.set_entry_point("retrieve")
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", END)
    return graph.compile()
