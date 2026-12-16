import time
from typing import Dict, Any, Optional


class AsyncTaskManager:
    """
    HỆ THỐNG QUẢN LÝ HÀNG ĐỢI XỬ LÝ NGẦM BẤT ĐỒNG BỘ (ASYNC TASK QUEUE)
    ------------------------------------------------------------------
    Quản lý tác vụ phân tích nền với giới hạn bộ nhớ chặt chẽ (tối đa 100 tác vụ, TTL 30 phút).
    """

    MAX_TASKS = 100
    TASK_TTL_SECONDS = 1800

    def __init__(self):
        self._tasks: Dict[str, Dict[str, Any]] = {}

    def create_task(self, task_id: str, filename: str) -> Dict[str, Any]:
        self._prune_old_tasks()
        while len(self._tasks) >= self.MAX_TASKS:
            oldest_id = min(
                self._tasks,
                key=lambda tid: self._tasks[tid].get("created_at", 0),
            )
            del self._tasks[oldest_id]

        now = time.time()
        task_info = {
            "task_id": task_id,
            "filename": filename,
            "status": "QUEUED",
            "progress_percent": 5,
            "current_stage": "Đang tiếp nhận tệp vào hàng đợi thẩm định pháp y...",
            "created_at": now,
            "updated_at": now,
            "result": None,
            "error": None,
        }
        self._tasks[task_id] = task_info
        return task_info

    def update_progress(
        self,
        task_id: str,
        stage: str,
        percent: int,
        status: str = "PROCESSING",
        result: Optional[Dict[str, Any]] = None,
        error: Optional[str] = None,
    ):
        if task_id in self._tasks:
            self._tasks[task_id]["status"] = status
            self._tasks[task_id]["current_stage"] = stage
            self._tasks[task_id]["progress_percent"] = max(0, min(100, percent))
            self._tasks[task_id]["updated_at"] = time.time()
            if result is not None:
                self._tasks[task_id]["result"] = result
            if error is not None:
                self._tasks[task_id]["error"] = error

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        self._prune_old_tasks()
        return self._tasks.get(task_id)

    def _prune_old_tasks(self):
        """Tự động dọn dẹp các tác vụ cũ quá 30 phút để tối ưu RAM"""
        now = time.time()
        expired = [
            tid for tid, t in self._tasks.items()
            if now - t.get("created_at", 0) > self.TASK_TTL_SECONDS
        ]
        for tid in expired:
            del self._tasks[tid]


async_task_manager = AsyncTaskManager()
