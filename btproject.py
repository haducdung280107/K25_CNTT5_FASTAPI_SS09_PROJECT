from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Team Task Management API")

tasks_db: List[Dict[str, Any]] = [
    {
        "id": 1,
        "title": "Thiet ke database Shop AI",
        "description": "Xay dung bang va toi uu index",
        "assignee": "QuyDev",
        "priority": 1,
        "status": "todo",
        "created_at": "2026-07-01T09:00:00Z"
    },
    {
        "id": 2,
        "title": "Code bo API Authen",
        "description": "Trien khai filter verify JWT token",
        "assignee": "FixerQ",
        "priority": 2,
        "status": "done",
        "created_at": "2026-07-01T10:00:00Z"
    }
]

class TaskCreateSchema(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str = Field(..., min_length=1)
    assignee: str = Field(..., min_length=1)
    priority: int = Field(..., ge=1, le=5)

class TaskStatusUpdateSchema(BaseModel):
    status: str = Field(..., min_length=1)

def get_current_iso_time() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def make_unified_envelope(
    status_code: int,
    message: str,
    data: Any = None,
    error: Optional[str] = None,
    path: str = ""
) -> Dict[str, Any]:
    return {
        "statusCode": status_code,
        "message": message,
        "data": data,
        "error": error,
        "timestamp": get_current_iso_time(),
        "path": path
    }

class CustomAppException(Exception):
    def __init__(self, status_code: int, message: str, error_code: str, details: str):
        self.status_code = status_code
        self.message = message
        self.error_code = error_code
        self.details = details

@app.exception_handler(CustomAppException)
async def custom_app_exception_handler(request: Request, exc: CustomAppException):
    envelope = make_unified_envelope(
        status_code=exc.status_code,
        message=exc.message,
        data=None,
        error=f"{exc.error_code}: {exc.details}",
        path=request.url.path
    )
    return JSONResponse(status_code=exc.status_code, content=envelope)

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    envelope = make_unified_envelope(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        message="Lỗi: Dữ liệu đầu vào không hợp lệ hoặc sai định dạng quy định!",
        data=None,
        error="ERR-VAL-422: Validation error at Request Body fields constraint layout.",
        path=request.url.path
    )
    return JSONResponse(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, content=envelope)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    envelope = make_unified_envelope(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Lỗi hệ thống nội bộ, vui lòng thử lại sau!",
        data=None,
        error=f"ERR-SYS-500: An unexpected runtime error occurred.",
        path=request.url.path
    )
    return JSONResponse(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, content=envelope)

def calculate_team_metrics() -> Tuple[int, int, float]:
    total_tasks = len(tasks_db)
    if total_tasks == 0:
        return 0, 0, 0.0
    completed_tasks = sum(1 for task in tasks_db if task.get("status") == "done")
    completion_rate_percentage = round((completed_tasks / total_tasks) * 100, 1)
    return total_tasks, completed_tasks, completion_rate_percentage

@app.get("/tasks")
async def get_all_tasks(request: Request, status: Optional[str] = None):
    if status:
        filtered_tasks = [task for task in tasks_db if task.get("status") == status]
    else:
        filtered_tasks = tasks_db
    
    envelope = make_unified_envelope(
        status_code=status.HTTP_200_OK,
        message="Lấy danh sách công việc thành công!",
        data=filtered_tasks,
        error=None,
        path=request.url.path
    )
    return JSONResponse(status_code=status.HTTP_200_OK, content=envelope)

@app.post("/tasks")
async def create_task(request: Request, task_in: TaskCreateSchema):
    cleaned_title = task_in.title.strip()
    cleaned_assignee = task_in.assignee.strip()
    
    for task in tasks_db:
        if task.get("title").strip().lower() == cleaned_title.lower():
            raise CustomAppException(
                status_code=status.HTTP_400_BAD_REQUEST,
                message="Lỗi: Tiêu đề công việc này đã tồn tại trong nhóm!",
                error_code="ERR-TASK-01",
                details="Task conflict: Title field duplicates an existing record."
            )
            
    max_id = max([task.get("id", 0) for task in tasks_db]) if tasks_db else 0
    new_id = max_id + 1
    
    new_task = {
        "id": new_id,
        "title": cleaned_title,
        "description": task_in.description,
        "assignee": cleaned_assignee,
        "priority": task_in.priority,
        "status": "todo",
        "created_at": get_current_iso_time()
    }
    tasks_db.append(new_task)
    
    envelope = make_unified_envelope(
        status_code=status.HTTP_201_CREATED,
        message="Khởi tạo công việc mới thành công!",
        data=new_task,
        error=None,
        path=request.url.path
    )
    return JSONResponse(status_code=status.HTTP_201_CREATED, content=envelope)

@app.put("/tasks/{task_id}")
async def update_task_status(request: Request, task_id: int, status_in: TaskStatusUpdateSchema):
    target_task = None
    for task in tasks_db:
        if task.get("id") == task_id:
            target_task = task
            break
            
    if not target_task:
        raise CustomAppException(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Lỗi: Không tìm thấy công việc yêu cầu!",
            error_code="ERR-TASK-03",
            details=f"Task with ID {task_id} not found."
        )
        
    if target_task.get("status") == "done":
        raise CustomAppException(
            status_code=status.HTTP_400_BAD_REQUEST,
            message="Lỗi: Không thể thay đổi trạng thái của công việc đã hoàn thành!",
            error_code="ERR-TASK-04",
            details="Task status transition blocked: Task is already 'done'."
        )
        
    target_task["status"] = status_in.status
    
    envelope = make_unified_envelope(
        status_code=status.HTTP_200_OK,
        message="Cập nhật tiến độ công việc thành công!",
        data=target_task,
        error=None,
        path=request.url.path
    )
    return JSONResponse(status_code=status.HTTP_200_OK, content=envelope)

@app.get("/tasks/analytics/dashboard")
async def get_dashboard_analytics(request: Request):
    total_tasks, completed_tasks, completion_rate_percentage = calculate_team_metrics()
    
    dashboard_data = {
        "total_tasks": total_tasks,
        "completed_tasks": completed_tasks,
        "completion_rate_percentage": completion_rate_percentage
    }
    
    envelope = make_unified_envelope(
        status_code=status.HTTP_200_OK,
        message="Lấy số liệu thống kê hiệu suất nhóm thành công!",
        data=dashboard_data,
        error=None,
        path=request.url.path
    )
    return JSONResponse(status_code=status.HTTP_200_OK, content=envelope)