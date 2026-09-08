from duckduckgo_search import DDGS
import os
import json
import subprocess
import tempfile
import shutil
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

# --- SETUP NEBIUS & FASTAPI ---
client = OpenAI(
    base_url="https://api.tokenfactory.nebius.com/v1/",
    api_key=os.environ.get("NEBIUS_API_KEY"),
)

try:
    ACTIVE_MODEL = client.models.list().data[0].id 
except:
    ACTIVE_MODEL = "nvidia/Llama-3.1-Nemotron-70B-Instruct-HF"

app = FastAPI(title="Nebius Hackathon Codebase Agent API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- DEFINE THE DATA SCHEMAS ---
class QueryRequest(BaseModel):
    prompt: str = Field(..., description="The user's input string")

class AgentResponse(BaseModel):
    status: str = Field(description="success or error")
    answer: str = Field(description="The final agent response")
    tools_used: list[str] = Field(default=[], description="List of tools the agent decided to use")

# --- THE AGENT TOOLS ---
CLONED_REPO_PATH = None

def clone_and_map_repo(repo_url: str):
    """Clones a github repo to a temp folder and returns the file tree."""
    global CLONED_REPO_PATH
    CLONED_REPO_PATH = tempfile.mkdtemp()
    print(f"   [Tool] Cloning {repo_url}...")
    
    try:
        subprocess.run(["git", "clone", "--depth", "1", repo_url, CLONED_REPO_PATH], check=True, capture_output=True)
        
        tree = []
        for root, dirs, files in os.walk(CLONED_REPO_PATH):
            if '.git' in dirs:
                dirs.remove('.git')
            rel_root = os.path.relpath(root, CLONED_REPO_PATH)
            if rel_root == ".": rel_root = ""
            for file in files:
                tree.append(os.path.join(rel_root, file).lstrip("/"))
                
        tree_str = "\n".join(tree[:100])
        return f"Repo cloned successfully. File structure:\n{tree_str}"
    except Exception as e:
        return f"Failed to clone repo: {str(e)}"

def read_file_content(file_path: str):
    """Reads the text inside a specific code file."""
    global CLONED_REPO_PATH
    if not CLONED_REPO_PATH:
        return "Error: No repository cloned yet."
        
    full_path = os.path.join(CLONED_REPO_PATH, file_path)
    try:
        with open(full_path, 'r', encoding='utf-8') as f:
            content = f.read(4000) 
            return f"--- Contents of {file_path} ---\n{content}"
    except Exception as e:
        return f"Could not read file: {str(e)}"

tools_schema = [
    {
        "type": "function",
        "function": {
            "name": "clone_and_map_repo",
            "description": "Clones a GitHub repository and returns its file structure. Use this FIRST.",
            "parameters": {
                "type": "object",
                "properties": {
                    "repo_url": {"type": "string", "description": "The HTTPS URL of the GitHub repository"}
                },
                "required": ["repo_url"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "read_file_content",
            "description": "Reads the code inside a specific file. Use this after you know the file structure.",
            "parameters": {
                "type": "object",
                "properties": {
                    "file_path": {"type": "string", "description": "The exact relative path to the file"}
                },
                "required": ["file_path"]
            }
        }
    }
]

# --- THE AGENT LOGIC ---
def run_agent(prompt: str):
    messages = [
        {"role": "system", "content": "You are a senior software engineer assistant. You help users understand open source codebases by cloning them and reading their files."},
        {"role": "user", "content": prompt}
    ]
    tools_used = []

    for _ in range(4):
        response = client.chat.completions.create(
            model=ACTIVE_MODEL,
            messages=messages,
            tools=tools_schema,
            tool_choice="auto",
            temperature=0.2
        )
        msg = response.choices[0].message
        
        if msg.tool_calls:
            messages.append(msg)
            for tool_call in msg.tool_calls:
                func_name = tool_call.function.name
                tools_used.append(func_name)
                print(f"🧠 Agent is running tool: {func_name}")
                
                if func_name == "clone_and_map_repo":
                    args = json.loads(tool_call.function.arguments)
                    result = clone_and_map_repo(args.get("repo_url", ""))
                elif func_name == "read_file_content":
                    args = json.loads(tool_call.function.arguments)
                    result = read_file_content(args.get("file_path", ""))
                    
                messages.append({
                    "tool_call_id": tool_call.id,
                    "role": "tool",
                    "name": func_name,
                    "content": result,
                })
        else:
            return {"status": "success", "answer": msg.content, "tools_used": tools_used}
            
    return {"status": "error", "answer": "Loop maxed out.", "tools_used": tools_used}


# --- THE API ENDPOINTS ---
@app.post("/api/chat", response_model=AgentResponse)
async def chat_endpoint(request: QueryRequest):
    try:
        result = run_agent(request.prompt)
        return AgentResponse(**result)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/")
async def root():
    return {"status": "API is running", "model": ACTIVE_MODEL}
