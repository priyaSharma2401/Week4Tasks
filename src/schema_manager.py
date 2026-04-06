from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import FAISS

def create_schema_index():
    # Database columns metadata
    schema_info = [
        "Column: book_id - Unique ID of the book",
        "Column: title - Name of the book",
        "Column: author_name - Writer or creator of the book",
        "Column: stock_count - Number of copies available",
        "Column: price - Cost of the book"
    ]
    
    embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
    vector_db = FAISS.from_texts(schema_info, embeddings)
    vector_db.save_local("data/faiss_index")
    print("Schema Index created with Top-K capability!")

if __name__ == "__main__":
    create_schema_index()