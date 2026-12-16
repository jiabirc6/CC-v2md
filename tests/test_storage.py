from pathlib import Path
from app.storage.db import TaskStore
from app.storage.exporter import export_markdown_to_dir


def test_task_store_crud(tmp_path: Path):
    store = TaskStore(tmp_path / "test.db")
    task_id = store.create_task("raw input", "https://youtu.be/abc", "youtube")
    task = store.get_task(task_id)
    assert task is not None
    assert task["status"] == "pending"

    store.update_task(
        task_id,
        status="completed",
        title="测试标题",
        author="测试作者",
        transcript="逐字稿",
        markdown="# 测试标题",
    )
    updated = store.get_task(task_id)
    assert updated["status"] == "completed"
    assert updated["title"] == "测试标题"

    items = store.list_tasks()
    assert len(items) == 1

    assert store.delete_task(task_id) is True
    assert store.get_task(task_id) is None


def test_export_markdown_to_dir(tmp_path: Path):
    out_file = export_markdown_to_dir(
        export_dir=tmp_path,
        title="测试: 视频/标题",
        markdown="# 内容",
    )
    assert out_file.exists()
    assert out_file.read_text(encoding="utf-8") == "# 内容"
