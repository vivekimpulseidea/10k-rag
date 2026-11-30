from dotenv import load_dotenv
load_dotenv()
from langsmith import Client, evaluate
from langchain_chroma import Chroma
from src.graph import build_graph
from langchain_openai import OpenAIEmbeddings

client = Client()
if not client.has_dataset(dataset_name="10k-qa"):
    client.create_dataset("10k-qa")
client.create_example(
    dataset_name="10k-qa",
    inputs={"question": "What is the total liabilities?", "documents": [], "answer": ""},
    outputs={"answer": "The total liabilities are $100,000."},
    metadata={"Company": "Meta"},
)
vs = Chroma(
    persist_directory="./chroma_db",
    embedding_function=OpenAIEmbeddings(model="text-embedding-3-small"),
)
app = build_graph(vs)
def target(inputs):
    return {"answer": app.invoke({"question": inputs["question"], "documents": [], "answer": ""})["answer"]}

def exact(outputs, reference_outputs):
    return {"key": "contains_answer", "score": reference_outputs["answer"] in outputs["answer"]}


evaluate(target, data="10k-qa", evaluators=[exact])