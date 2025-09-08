from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import json
import sqlite3
from datetime import datetime

app = FastAPI(title="MCP Server Example", version="1.0.0")

# Models untuk MCP Protocol
class MCPRequest(BaseModel):
    method: str
    params: Optional[Dict[str, Any]] = None

class MCPResponse(BaseModel):
    result: Optional[Any] = None
    error: Optional[str] = None

class Resource(BaseModel):
    uri: str
    name: str
    mimeType: str
    description: Optional[str] = None

class Tool(BaseModel):
    name: str
    description: str
    inputSchema: Dict[str, Any]

# Database setup (contoh)
def init_db():
    conn = sqlite3.connect('example.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            department TEXT NOT NULL,
            salary REAL NOT NULL,
            hire_date TEXT NOT NULL
        )
    ''')
    
    # Insert sample data
    cursor.execute("DELETE FROM employees")  # Clear existing data
    sample_data = [
        (1, "John Doe", "Engineering", 75000, "2023-01-15"),
        (2, "Jane Smith", "Marketing", 65000, "2023-02-20"),
        (3, "Bob Johnson", "Sales", 60000, "2023-03-10"),
    ]
    cursor.executemany("INSERT INTO employees VALUES (?, ?, ?, ?, ?)", sample_data)
    conn.commit()
    conn.close()

init_db()

# MCP Protocol Endpoints

@app.post("/mcp/initialize")
async def initialize():
    """Initialize MCP session"""
    return MCPResponse(result={
        "protocolVersion": "2024-11-05",
        "capabilities": {
            "resources": {"subscribe": True},
            "tools": {"listChanged": True},
            "prompts": {}
        },
        "serverInfo": {
            "name": "example-server",
            "version": "1.0.0"
        }
    })

@app.post("/mcp/resources/list")
async def list_resources():
    """List available resources"""
    resources = [
        Resource(
            uri="sqlite://employees",
            name="Employee Database",
            mimeType="application/json",
            description="Company employee information"
        ),
        Resource(
            uri="file://reports/monthly",
            name="Monthly Reports",
            mimeType="application/json",
            description="Monthly business reports"
        )
    ]
    
    return MCPResponse(result={"resources": [r.dict() for r in resources]})

@app.post("/mcp/resources/read")
async def read_resource(request: MCPRequest):
    """Read specific resource"""
    uri = request.params.get("uri") if request.params else None
    
    if not uri:
        return MCPResponse(error="URI parameter required")
    
    if uri == "sqlite://employees":
        # Read from database
        conn = sqlite3.connect('example.db')
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM employees")
        rows = cursor.fetchall()
        conn.close()
        
        employees = []
        for row in rows:
            employees.append({
                "id": row[0],
                "name": row[1], 
                "department": row[2],
                "salary": row[3],
                "hire_date": row[4]
            })
        
        return MCPResponse(result={
            "contents": [{
                "uri": uri,
                "mimeType": "application/json",
                "text": json.dumps(employees, indent=2)
            }]
        })
    
    elif uri == "file://reports/monthly":
        # Simulate monthly report data
        report_data = {
            "month": "November 2024",
            "revenue": 150000,
            "expenses": 120000,
            "profit": 30000,
            "employee_count": 3,
            "top_department": "Engineering"
        }
        
        return MCPResponse(result={
            "contents": [{
                "uri": uri,
                "mimeType": "application/json", 
                "text": json.dumps(report_data, indent=2)
            }]
        })
    
    return MCPResponse(error=f"Resource not found: {uri}")

@app.post("/mcp/tools/list")
async def list_tools():
    """List available tools"""
    tools = [
        Tool(
            name="query_employees",
            description="Query employee database with filters",
            inputSchema={
                "type": "object",
                "properties": {
                    "department": {
                        "type": "string",
                        "description": "Filter by department"
                    },
                    "min_salary": {
                        "type": "number",
                        "description": "Minimum salary filter"
                    }
                }
            }
        ),
        Tool(
            name="add_employee", 
            description="Add new employee to database",
            inputSchema={
                "type": "object",
                "properties": {
                    "name": {"type": "string"},
                    "department": {"type": "string"},
                    "salary": {"type": "number"}
                },
                "required": ["name", "department", "salary"]
            }
        )
    ]
    
    return MCPResponse(result={"tools": [t.dict() for t in tools]})

@app.post("/mcp/tools/call")
async def call_tool(request: MCPRequest):
    """Execute a tool"""
    if not request.params:
        return MCPResponse(error="Parameters required")
    
    tool_name = request.params.get("name")
    arguments = request.params.get("arguments", {})
    
    if tool_name == "query_employees":
        conn = sqlite3.connect('example.db')
        cursor = conn.cursor()
        
        query = "SELECT * FROM employees WHERE 1=1"
        params = []
        
        if arguments.get("department"):
            query += " AND department = ?"
            params.append(arguments["department"])
        
        if arguments.get("min_salary"):
            query += " AND salary >= ?"
            params.append(arguments["min_salary"])
        
        cursor.execute(query, params)
        rows = cursor.fetchall()
        conn.close()
        
        employees = []
        for row in rows:
            employees.append({
                "id": row[0],
                "name": row[1],
                "department": row[2], 
                "salary": row[3],
                "hire_date": row[4]
            })
        
        return MCPResponse(result={
            "content": [{
                "type": "text",
                "text": f"Found {len(employees)} employees matching criteria:\n" + 
                       json.dumps(employees, indent=2)
            }]
        })
    
    elif tool_name == "add_employee":
        required_fields = ["name", "department", "salary"]
        for field in required_fields:
            if field not in arguments:
                return MCPResponse(error=f"Missing required field: {field}")
        
        conn = sqlite3.connect('example.db')
        cursor = conn.cursor()
        
        hire_date = datetime.now().strftime("%Y-%m-%d")
        cursor.execute(
            "INSERT INTO employees (name, department, salary, hire_date) VALUES (?, ?, ?, ?)",
            (arguments["name"], arguments["department"], arguments["salary"], hire_date)
        )
        
        employee_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return MCPResponse(result={
            "content": [{
                "type": "text", 
                "text": f"Successfully added employee {arguments['name']} with ID {employee_id}"
            }]
        })
    
    return MCPResponse(error=f"Unknown tool: {tool_name}")

# Regular API endpoints for dashboard
@app.get("/")
async def root():
    return {"message": "MCP Server is running", "version": "1.0.0"}

@app.get("/dashboard/employees")
async def get_employees():
    """Dashboard endpoint to view employees"""
    conn = sqlite3.connect('example.db')
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM employees")
    rows = cursor.fetchall()
    conn.close()
    
    employees = []
    for row in rows:
        employees.append({
            "id": row[0],
            "name": row[1],
            "department": row[2],
            "salary": row[3],
            "hire_date": row[4]
        })
    
    return employees

@app.get("/dashboard/stats")
async def get_stats():
    """Dashboard endpoint for statistics"""
    conn = sqlite3.connect('example.db')
    cursor = conn.cursor()
    
    # Get total employees
    cursor.execute("SELECT COUNT(*) FROM employees")
    total_employees = cursor.fetchone()[0]
    
    # Get average salary
    cursor.execute("SELECT AVG(salary) FROM employees")
    avg_salary = cursor.fetchone()[0]
    
    # Get department counts
    cursor.execute("SELECT department, COUNT(*) FROM employees GROUP BY department")
    dept_counts = dict(cursor.fetchall())
    
    conn.close()
    
    return {
        "total_employees": total_employees,
        "average_salary": round(avg_salary, 2) if avg_salary else 0,
        "departments": dept_counts
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)