import sqlite3
import os
import re
from typing import TypedDict, Annotated
from dotenv import load_dotenv
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langgraph.graph import StateGraph, START, END

# 1. State Definition
class AgentState(TypedDict):
    query: str
    sql_query: str
    error: str
    result: str
    retry_count: int

load_dotenv()

# 2. LLM Setup
hf_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")

llm_endpoint = HuggingFaceEndpoint(
    repo_id="meta-llama/Llama-3.1-8B-Instruct",
    task="text-generation",
    temperature=0.1,
    max_new_tokens=256,
    huggingfacehub_api_token=hf_token
)

llm = ChatHuggingFace(llm=llm_endpoint, token=hf_token)

# --- UTILS ---

def get_db_schema():
    db_path = "data/inventory.db"
    try:
        with sqlite3.connect(db_path, timeout=10) as conn:
            cursor = conn.cursor()
            # 1. Query table structure
            cursor.execute("SELECT sql FROM sqlite_master WHERE type='table';")
            schemas = cursor.fetchall()
            
            # 2. FIX: 's' ek tuple hai, humein s chahiye string ke liye
            # Aur check karna zaroori hai ki s null na ho
            schema_list = []
            for s in schemas:
                if s and s:
                    schema_list.append(str(s))
            
            schema_text = "\n".join(schema_list)
            
            # Ye debug line terminal mein check karne ke liye:
            print(f"--- DEBUG: Schema Loaded ({len(schema_list)} tables) ---")
            
            return schema_text if schema_text else "No tables found."
            
    except Exception as e:
        # 3. Yahan error print hoga agar connection fail hua
        print(f"--- SCHEMA ERROR DETAILS: {str(e)} ---")
        return "Schema unavailable."

# --- NODES ---

def sql_generator(state: AgentState):
    print("--- GENERATING SQL (Dynamic Mode) ---")
    
    current_schema = get_db_schema()
    error_msg = state.get('error', "")
    error_context = f"\n[ALERT] Previous attempt failed: {error_msg}. Fix the SQL." if error_msg else ""

    prompt = f"""<s>[INST] 
You are a SQLite Expert. 
CURRENT DATABASE SCHEMA:
{current_schema}

Instructions:
1. Generate SQL based on the schema above.
2. Use 'LIKE' for case-insensitive text matching.
3. Return ONLY the SQL code. No explanation or markdown.
{error_context}

User Question: {state['query']}
[/INST]"""

    response_obj = llm.invoke(prompt)
    raw_content = response_obj.content 

    if isinstance(raw_content, list):
        raw_content = " ".join(str(item) for item in raw_content)
    
    sql_pattern = r"(SELECT|INSERT|UPDATE|DELETE|CREATE|PRAGMA|DROP)\s+.*?(?:;|$)"
    match = re.search(sql_pattern, raw_content, re.IGNORECASE | re.DOTALL)
    
    if match:
        clean_sql = match.group(0).strip()
    else:
        # FIX: Correctly handling the split/strip for lists
        lines = [l.strip() for l in str(raw_content).split(';') if l.strip()]
        clean_sql = lines + ";" if lines else ""

    # Clean leftover markdown tags
    clean_sql = re.sub(r"```sql|```|\[|\]", "", clean_sql).strip()

    print(f"DEBUG: Generated SQL -> {clean_sql}")
    return {"sql_query": clean_sql, "retry_count": state.get('retry_count', 0) + 1}


def sql_executor(state: AgentState):
    print(f"--- EXECUTING: {state['sql_query']} ---")
    db_path = "data/inventory.db"
    
    try:
        with sqlite3.connect(db_path, timeout=10) as conn:
            cursor = conn.cursor()
            cursor.execute(state['sql_query'])
            
            query_upper = state['sql_query'].upper()
            if any(cmd in query_upper for cmd in ["INSERT", "UPDATE", "DELETE", "CREATE", "DROP"]):
                conn.commit()
                result = "Success: Database updated successfully."
            else:
                rows = cursor.fetchall()
                result = str(rows)
            
            return {"result": result, "error": None}
            
    except sqlite3.IntegrityError as e:
        error_msg = str(e)
        if "UNIQUE constraint failed" in error_msg:
            err = f"VALIDATION_ERROR: Duplicate ID! Record already exists."
        elif "NOT NULL constraint failed" in error_msg:
            err = f"VALIDATION_ERROR: Missing data for a required column."
        else:
            err = f"VALIDATION_ERROR: {error_msg}"
        return {"error": err, "result": None}
        
    except Exception as e:
        return {"error": str(e), "result": None}


def answer_synthesizer(state: AgentState):
    print("--- GENERATING FINAL ANSWER ---")
    
    db_result = state.get('result', "")
    error_msg = state.get('error', "")
    
    input_to_llm = f"Error: {error_msg}" if error_msg else f"Data: {db_result}"
    
    prompt = f"""<s>[INST] 
You are a Database Specialist. 
User Query: {state['query']}
{input_to_llm}

Instructions:
1. If VALIDATION_ERROR, explain clearly in Hinglish.
2. If data is a list, use a Markdown Table.
3. No creative follow-up questions. No jargon.
4. If successful update, just give a 1-line confirmation.
5. DO NOT hallucinate and add or remove any rows or columns.
6. If 'Actual Table is empty '[]', DO NOT create a table header. Just say "Table is empty"
7. If data exists, use ONLY the column names defined in the DATABASE SCHEMA above.
[/INST]"""

    response_obj = llm.invoke(prompt)
    clean_answer = re.sub(r"<s>|\[INST\]|\[/INST\]|</s>", "", response_obj.content).strip()
    return {"result": clean_answer}

# --- LOGIC & GRAPH ---

def should_continue(state: AgentState):
    error = state.get('error', "")
    if error and "VALIDATION_ERROR" in error:
        return "synthesize"
    if error and state.get('retry_count', 0) < 3:
        print(f"--- RETRYING ({state['retry_count']}) ---")
        return "retry"
    return "synthesize"

workflow = StateGraph(AgentState)

workflow.add_node("generator", sql_generator)
workflow.add_node("executor", sql_executor)
workflow.add_node("synthesizer", answer_synthesizer)

workflow.add_edge(START, "generator")
workflow.add_edge("generator", "executor")

workflow.add_conditional_edges(
    "executor",
    should_continue,
    {
        "retry": "generator",
        "synthesize": "synthesizer"
    }
)

workflow.add_edge("synthesizer", END)

app = workflow.compile()